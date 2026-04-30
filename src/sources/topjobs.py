from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from src.models import JobRecord
from src.sources.base import JobSource
from src.utils.text import (
    clean,
    extract_email,
    extract_phone,
    extract_skills,
    infer_job_type,
    infer_work_mode,
)
from src.utils.dates import parse_date

# IT-related categories — most relevant for tech / AI jobs
# Only the top 2 are scraped by default to keep runtime reasonable.
# Add more in sources.yaml if needed.
IT_CATEGORIES = [
    ("SDQ", "IT-Sware/DB/QA/Web/Graphics/GIS"),
    ("RDS", "R&D/Science/Research"),
    ("HNS", "IT-HWare/Networks/Systems"),
]

# Pattern to identify a vacancy row by its id attribute
TR_ID_RE = re.compile(r"^tr\d+$")


class TopJobsSource(JobSource):
    source_name = "topjobs.lk"
    BASE_URL = "https://www.topjobs.lk"
    HOME_URL = "https://topjobs.lk/"

    def search(self, keywords: list[str], searched_role: str = "") -> list[JobRecord]:
        """
        Override: fetch each category page ONCE and filter across all keywords.
        This avoids N_keywords × N_categories HTTP requests.
        """
        self.logger.info("[topjobs] Starting optimized category search (%d keywords)", len(keywords))

        home_resp = self._get(self.HOME_URL)
        if not home_resp:
            self.logger.warning("[topjobs] Could not reach homepage")
            return []

        m = re.search(r"jsessionid=([A-Za-z0-9+/]+)", home_resp.text)
        jsid = m.group(1) if m else ""

        all_records: list[JobRecord] = []
        for cat_code, cat_name in IT_CATEGORIES:
            self.logger.info("[topjobs] Category: %s", cat_name)
            cat_raw = self._fetch_category_pages(cat_code, jsid)

            for kw in keywords:
                kw_lower = kw.lower()
                matched = [
                    r for r in cat_raw
                    if kw_lower in r.title.lower() or kw_lower in r.description.lower()
                ]
                for r in matched:
                    import copy as _copy
                    tagged = _copy.copy(r)
                    tagged.searched_role = searched_role
                    tagged.matched_keyword = kw
                    all_records.append(tagged)

            self.logger.info(
                "[topjobs] %s: %d raw rows, contributed to totals",
                cat_code, len(cat_raw),
            )
            time.sleep(self.rate_limit)

        self.logger.info("[topjobs] Total matched records: %d", len(all_records))
        return all_records

    def _fetch_category_pages(self, cat_code: str, jsid: str) -> list[JobRecord]:
        records: list[JobRecord] = []
        for pg in range(1, self.max_pages + 1):
            if jsid:
                url = f"{self.BASE_URL}/applicant/vacancybyfunctionalarea.jsp;jsessionid={jsid}?FA={cat_code}"
            else:
                url = f"{self.BASE_URL}/applicant/vacancybyfunctionalarea.jsp?FA={cat_code}"
            if pg > 1:
                url += f"&pg={pg}"
            resp = self._get(url)
            if not resp:
                break
            soup = BeautifulSoup(resp.text, "lxml")
            page_records = self._parse_vacancy_table(soup, "", "")
            records.extend(page_records)
            if not self._has_next_page(soup):
                break
            time.sleep(self.rate_limit)
        return records

    def _search_keyword(self, keyword: str, searched_role: str) -> list[JobRecord]:
        # Not used — overridden by search()
        return []

    # ------------------------------------------------------------------
    # Parse the vacancy listing table
    # ------------------------------------------------------------------
    def _parse_vacancy_table(
        self, soup: BeautifulSoup, keyword: str, searched_role: str
    ) -> list[JobRecord]:
        records: list[JobRecord] = []

        # Each job row has id="trN" where N is the row index
        job_rows = soup.find_all("tr", id=TR_ID_RE)
        if not job_rows:
            # Fallback: find any tr with an onclick that calls createAlert
            job_rows = [
                r for r in soup.find_all("tr")
                if r.get("onclick", "").startswith("createAlert(")
            ]

        for row in job_rows:
            try:
                rec = self._parse_row(row, keyword, searched_role)
                if rec and rec.title:
                    records.append(rec)
            except Exception as exc:
                self.logger.debug("[topjobs] row parse error: %s", exc)

        return records

    def _parse_row(
        self, row: Any, keyword: str, searched_role: str
    ) -> JobRecord | None:
        cells = row.find_all("td")
        if len(cells) < 3:
            return None

        # --- Vacancy ID (cell 1) ---
        vacancy_id = clean(cells[1].get_text()) if len(cells) > 1 else ""

        # --- Title and Company (cell 2) ---
        content_cell = cells[2]
        title_el = content_cell.find("h2")
        company_el = content_cell.find("h1")
        title = clean(title_el.get_text()) if title_el else ""
        company = clean(company_el.get_text()) if company_el else ""

        if not title:
            return None

        # --- Description (cell 3) ---
        desc = clean(cells[3].get_text()) if len(cells) > 3 else ""

        # --- Dates (cells 4 and 5) ---
        posted_text = clean(cells[4].get_text()) if len(cells) > 4 else ""
        closing_text = clean(cells[5].get_text()) if len(cells) > 5 else ""

        # --- Location (cell 6) ---
        location = clean(cells[6].get_text()) if len(cells) > 6 else ""

        # --- Build job URL from onclick ---
        onclick = row.get("onclick", "")
        job_url = self._build_job_url(onclick, row)

        # --- Job codes from hidden spans ---
        jc_span = content_cell.find("span", id=re.compile(r"hdnJC\d+"))
        job_code = clean(jc_span.get_text()) if jc_span else ""

        full_text = f"{title} {company} {desc} {location}"

        return JobRecord(
            source=self.source_name,
            source_job_id=vacancy_id or job_code,
            searched_role=searched_role,
            matched_keyword=keyword,
            title=title,
            company=company,
            location=location,
            posted_text=posted_text,
            posted_date=parse_date(posted_text),
            description=desc[:500],
            job_type=infer_job_type(full_text),
            work_mode=infer_work_mode(full_text),
            skills=extract_skills(full_text),
            apply_email=extract_email(full_text),
            phone_or_whatsapp=extract_phone(full_text),
            apply_url=job_url,
            source_url=job_url,
            scraped_at=datetime.now(),
        )

    def _build_job_url(self, onclick: str, row: Any) -> str:
        """
        Extract job URL from onclick="createAlert('rid','ac','jc','ec','token')".
        Fallback to commented-out link in row HTML.
        """
        m = re.search(
            r"createAlert\('(\d+)','([^']+)','([^']+)','([^']+)'",
            onclick,
        )
        if m:
            rid, ac, jc, ec = m.group(1), m.group(2), m.group(3), m.group(4)
            return (
                f"{self.BASE_URL}/employer/JobAdvertismentServlet"
                f"?rid={rid}&ac={ac}&jc={jc}&ec={ec}"
                f"&pg=applicant/vacancybyfunctionalarea.jsp"
            )

        # Fallback: parse commented anchor tag in row
        row_html = str(row)
        m2 = re.search(r"JobAdvertismentServlet\?[^'\"]+", row_html)
        if m2:
            return urljoin(self.BASE_URL, "/employer/" + m2.group(0))

        return ""

    def _has_next_page(self, soup: BeautifulSoup) -> bool:
        # topjobs shows a "Next" link for pagination
        next_link = soup.find("a", string=re.compile(r"next|»|>", re.I))
        if next_link:
            return True
        # Check for explicit page number links beyond current
        return False

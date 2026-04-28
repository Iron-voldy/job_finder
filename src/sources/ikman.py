from __future__ import annotations

import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote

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

# JS snippet to extract structured job card data from a rendered ikman page
_EXTRACT_JS = """
() => {
    let links = Array.from(document.querySelectorAll('a[href*="/en/ad/"]'));
    return links.map(a => {
        let childTexts = Array.from(a.querySelectorAll('span, p, h2, h3, div'))
            .map(el => el.innerText ? el.innerText.trim() : '').filter(t => t.length > 0);
        let rawLines = a.innerText.split('\\n').map(s => s.trim()).filter(s => s);
        return {href: a.href, childTexts: childTexts, rawLines: rawLines, fullText: a.innerText};
    });
}
"""

_NO_RESULT_JS = (
    "() => document.body.innerText.includes('did not find') "
    "|| document.body.innerText.includes('No results')"
)

_NEXT_PAGE_JS = (
    "() => Array.from(document.querySelectorAll('a')).some(a => /next/i.test(a.innerText))"
)

# Sri Lankan city names used for location detection
_SL_CITIES = {
    "Colombo", "Kandy", "Galle", "Negombo", "Jaffna", "Trincomalee",
    "Batticaloa", "Badulla", "Ratnapura", "Kurunegala", "Anuradhapura",
    "Matara", "Hambantota", "Gampaha", "Kotte", "Dehiwala", "Moratuwa",
    "Sri Lanka", "Western Province",
}

_NAV_WORDS = {"Login", "Chat", "POST JOB", "Browse", "Back to", "More from"}


class IkmanSource(JobSource):
    source_name = "ikman.lk"

    BASE_URL = "https://ikman.lk"
    SEARCH_URL = "https://ikman.lk/en/ads/sri-lanka/jobs"

    # ------------------------------------------------------------------
    # Override search: single browser session for all keywords
    # ------------------------------------------------------------------
    # Short keywords that actually return results on ikman.lk's job section
    # Multi-word AI/ML terms typically return 0 results; broad terms work better.
    _BROAD_TERMS = [
        "software engineer", "data scientist", "engineer",
        "developer", "AI", "analyst", "intern",
    ]

    def search(self, keywords: list[str], searched_role: str = "") -> list[JobRecord]:
        # ikman.lk has very few specialized tech roles.
        # Use broad search terms from the keyword list, capped at 5.
        broad_kws = [
            kw for kw in keywords
            if any(t in kw.lower() for t in ["engineer", "developer", "scientist", "ai", "analyst", "intern"])
        ]
        unique_kws = list(dict.fromkeys(broad_kws))[:5]
        if not unique_kws:
            unique_kws = ["engineer"]
        self.logger.info(
            "[ikman] Single-session search: %d keywords", len(unique_kws)
        )

        try:
            from playwright.sync_api import sync_playwright
            from src.utils.browser import get_launch_kwargs
        except ImportError:
            self.logger.warning("[ikman] playwright not installed")
            return []

        all_records: list[JobRecord] = []
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(**get_launch_kwargs())
                ctx = browser.new_context(
                    user_agent=(
                        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                        "AppleWebKit/537.36 (KHTML, like Gecko) "
                        "Chrome/124.0.0.0 Safari/537.36"
                    ),
                    viewport={"width": 1280, "height": 800},
                )
                page = ctx.new_page()

                for keyword in unique_kws:
                    self.logger.info("[ikman] Searching: '%s'", keyword)
                    kw_recs = self._search_one_keyword(page, keyword, searched_role)
                    self.logger.info("[ikman] '%s' => %d records", keyword, len(kw_recs))
                    all_records.extend(kw_recs)
                    if kw_recs:
                        time.sleep(self.rate_limit)

                browser.close()
        except Exception as exc:
            self.logger.warning("[ikman] Playwright session failed: %s", exc)

        return all_records

    def _search_keyword(self, keyword: str, searched_role: str) -> list[JobRecord]:
        # Not used — overridden by search()
        return []

    # ------------------------------------------------------------------
    # Per-keyword page scraping (reuses existing browser page)
    # ------------------------------------------------------------------
    def _search_one_keyword(
        self, page: Any, keyword: str, searched_role: str
    ) -> list[JobRecord]:
        records: list[JobRecord] = []
        for pg in range(1, self.max_pages + 1):
            url = f"{self.SEARCH_URL}?query={quote(keyword)}"
            if pg > 1:
                url += f"&page={pg}"

            try:
                page.goto(url, timeout=45000, wait_until="domcontentloaded")
                page.wait_for_timeout(4000)
            except Exception as exc:
                self.logger.warning("[ikman] goto failed '%s' p%d: %s", keyword, pg, exc)
                break

            no_result = page.evaluate(_NO_RESULT_JS)
            if no_result:
                self.logger.info("[ikman] No results for '%s' page %d", keyword, pg)
                break

            job_links_data = page.evaluate(_EXTRACT_JS)
            if not job_links_data:
                break

            page_records = self._parse_job_links(job_links_data, keyword, searched_role)
            records.extend(page_records)

            has_next = page.evaluate(_NEXT_PAGE_JS)
            if not has_next or not page_records:
                break

            time.sleep(self.rate_limit)

        return records

    # ------------------------------------------------------------------
    # Parse job card data extracted by JavaScript
    # ------------------------------------------------------------------
    def _parse_job_links(
        self,
        job_links_data: list[dict],
        keyword: str,
        searched_role: str,
    ) -> list[JobRecord]:
        records: list[JobRecord] = []
        seen_hrefs: set[str] = set()

        for item in job_links_data:
            href = item.get("href", "")
            if not href or "/en/ad/" not in href:
                continue
            if href in seen_hrefs:
                continue
            seen_hrefs.add(href)

            raw_lines: list[str] = [t for t in item.get("rawLines", []) if t]
            full_text_raw: str = clean(item.get("fullText", ""))
            lines = raw_lines or [full_text_raw]

            if not lines or any(nav in lines[0] for nav in _NAV_WORDS):
                continue

            title, company, location, posted_text, salary_text = self._extract_fields(
                lines, full_text_raw
            )
            if not title or len(title) < 3:
                continue

            ad_id = ""
            m = re.search(r"/en/ad/.+?-(\d+)$", href)
            if m:
                ad_id = m.group(1)
            if not ad_id:
                m = re.search(r"/en/ad/([^/?#]+)", href)
                if m:
                    ad_id = m.group(1)

            combined = f"{title} {company} {location}"
            records.append(
                JobRecord(
                    source=self.source_name,
                    source_job_id=ad_id,
                    searched_role=searched_role,
                    matched_keyword=keyword,
                    title=title,
                    company=company,
                    location=location,
                    posted_text=posted_text,
                    posted_date=parse_date(posted_text),
                    salary_text=salary_text,
                    job_type=infer_job_type(combined),
                    work_mode=infer_work_mode(combined),
                    skills=extract_skills(combined),
                    apply_email=extract_email(combined),
                    phone_or_whatsapp=extract_phone(combined),
                    apply_url=href,
                    source_url=href,
                    scraped_at=datetime.now(),
                )
            )

        return records

    def _extract_fields(
        self, lines: list[str], full_text: str
    ) -> tuple[str, str, str, str, str]:
        title = lines[0] if lines else ""
        company = location = posted_text = salary_text = ""

        for line in lines[1:]:
            line_clean = re.sub(r"\bMEMBER\b", "", line).strip()
            is_location = any(city in line for city in _SL_CITIES) or (
                "," in line and re.search(r"[A-Z][a-z]+,\s+[A-Z]", line)
            )
            is_date = bool(
                re.search(r"\d+\s*(day|hour|week|month|min)s?\s*ago", line, re.I)
                or re.search(r"\d{1,2}[/-]\d{1,2}[/-]\d{2,4}", line)
            )
            is_salary = bool(re.search(r"(Rs|LKR|USD)\s*[\d,]+", line, re.I))

            if is_date and not posted_text:
                posted_text = line_clean
            elif is_salary and not salary_text:
                salary_text = line_clean
            elif is_location and not location:
                location = line.split(",")[0].strip() if "," in line else line_clean
            elif not company and not is_date and not is_salary and not is_location:
                company = line_clean

        return title, company, location, posted_text, salary_text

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


class XpressJobsSource(JobSource):
    source_name = "xpress.jobs"

    BASE_URL = "https://xpress.jobs"
    SEARCH_URL = "https://xpress.jobs/search"

    def _search_keyword(self, keyword: str, searched_role: str) -> list[JobRecord]:
        records: list[JobRecord] = []
        for page in range(1, self.max_pages + 1):
            page_records, has_next = self._fetch_page(keyword, searched_role, page)
            records.extend(page_records)
            if not has_next or not page_records:
                break
            time.sleep(self.rate_limit)
        return records

    def _fetch_page(
        self, keyword: str, searched_role: str, page: int
    ) -> tuple[list[JobRecord], bool]:
        params: dict[str, Any] = {
            "q": keyword,
            "page": page,
        }
        resp = self._get(self.SEARCH_URL, params=params)
        if resp is None:
            return [], False

        soup = BeautifulSoup(resp.text, "lxml")
        records = self._parse_listings(soup, keyword, searched_role)
        has_next = bool(soup.find("a", string=re.compile(r"next|»", re.I)))
        return records, has_next

    def _parse_listings(
        self, soup: BeautifulSoup, keyword: str, searched_role: str
    ) -> list[JobRecord]:
        records: list[JobRecord] = []
        cards = (
            soup.select("div.job-listing-item")
            or soup.select("div[class*='job']")
            or soup.select("article")
        )
        for card in cards:
            try:
                record = self._parse_card(card, keyword, searched_role)
                if record and record.title:
                    records.append(record)
            except Exception as exc:
                self.logger.debug("[xpressjobs] card parse error: %s", exc)
        return records

    def _parse_card(
        self, card: Any, keyword: str, searched_role: str
    ) -> JobRecord | None:
        title_el = card.select_one("h2 a") or card.select_one("h3 a") or card.select_one("a")
        title = clean(title_el.get_text()) if title_el else ""
        if not title:
            return None

        href = title_el.get("href", "") if title_el else ""
        if href and not href.startswith("http"):
            href = urljoin(self.BASE_URL, href)

        full_text = clean(card.get_text(" "))

        return JobRecord(
            source=self.source_name,
            searched_role=searched_role,
            matched_keyword=keyword,
            title=title,
            skills=extract_skills(full_text),
            apply_email=extract_email(full_text),
            phone_or_whatsapp=extract_phone(full_text),
            apply_url=href,
            source_url=href,
            scraped_at=datetime.now(),
        )

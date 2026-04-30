from __future__ import annotations

import copy
import re
import time
from datetime import datetime
from typing import Any
from urllib.parse import quote_plus, urljoin, urlparse

from bs4 import BeautifulSoup

from src.models import JobRecord
from src.sources.base import JobSource
from src.utils.dates import parse_date
from src.utils.text import (
    clean,
    extract_email,
    extract_phone,
    extract_skills,
    infer_job_type,
    infer_work_mode,
)


class JobseekerSource(JobSource):
    source_name = "jobseeker.lk"

    BASE_URL = "https://jobseeker.lk"

    def search(self, keywords: list[str], searched_role: str = "") -> list[JobRecord]:
        """
        Jobseeker.lk is a WordPress-style vacancy site. Broad category pages are
        more useful than exact searches, so fetch a small configured set once
        and filter it locally for all role keywords.
        """
        unique_keywords = list(dict.fromkeys(k for k in keywords if k.strip()))
        records_by_url: dict[str, JobRecord] = {}

        for url in self._listing_urls(unique_keywords):
            page_records = self._fetch_listing(url)
            for record in page_records:
                matched = self._first_matching_keyword(record, unique_keywords)
                if not matched:
                    continue
                tagged = copy.copy(record)
                tagged.searched_role = searched_role
                tagged.matched_keyword = matched
                records_by_url[tagged.source_url or tagged.source_job_id] = tagged
            time.sleep(self.rate_limit)

        records = list(records_by_url.values())
        self.logger.info("[jobseeker.lk] Role '%s': %d records", searched_role, len(records))
        return records

    def _search_keyword(self, keyword: str, searched_role: str) -> list[JobRecord]:
        # Not used; search() batches category pages for the role.
        return []

    def _listing_urls(self, keywords: list[str]) -> list[str]:
        urls: list[str] = []
        configured_paths = self.cfg.get(
            "category_paths",
            [
                "/",
                "/category/it-jobs/",
                "/category/internship/",
                "/category/remote-work-opportunity/",
            ],
        )

        for path in configured_paths:
            base = urljoin(self.BASE_URL, path)
            urls.extend(self._paginated_urls(base))

        search_terms = self._search_terms(keywords)
        for term in search_terms:
            urls.append(f"{self.BASE_URL}/?s={quote_plus(term)}")

        return list(dict.fromkeys(urls))

    def _paginated_urls(self, base_url: str) -> list[str]:
        urls = [base_url]
        for page in range(2, self.max_pages + 1):
            parsed = urlparse(base_url)
            path = parsed.path.rstrip("/")
            if path:
                paged = f"{parsed.scheme}://{parsed.netloc}{path}/page/{page}/"
            else:
                paged = f"{self.BASE_URL}/page/{page}/"
            urls.append(paged)
        return urls

    def _search_terms(self, keywords: list[str]) -> list[str]:
        preferred = [
            kw for kw in keywords
            if any(term in kw.lower() for term in ["ai", "data", "software", "developer", "engineer", "intern"])
        ]
        return list(dict.fromkeys(preferred or keywords))[: self.cfg.get("max_search_terms", 4)]

    def _fetch_listing(self, url: str) -> list[JobRecord]:
        resp = self._get(url)
        if not resp:
            return []
        soup = BeautifulSoup(resp.text, "lxml")
        return self._parse_listing(soup)

    def _parse_listing(self, soup: BeautifulSoup) -> list[JobRecord]:
        records: list[JobRecord] = []
        articles = soup.select("article")
        if not articles:
            articles = self._fallback_article_blocks(soup)

        for article in articles:
            try:
                record = self._parse_article(article)
                if record and record.title:
                    records.append(record)
            except Exception as exc:
                self.logger.debug("[jobseeker.lk] article parse error: %s", exc)
        return records

    def _fallback_article_blocks(self, soup: BeautifulSoup) -> list[Any]:
        blocks: list[Any] = []
        for heading in soup.find_all(["h2", "h3"]):
            if heading.find("a"):
                parent = heading.find_parent(["article", "div", "li"])
                if parent:
                    blocks.append(parent)
        return blocks

    def _parse_article(self, article: Any) -> JobRecord | None:
        title_el = (
            article.select_one(".entry-title a")
            or article.select_one("h2 a")
            or article.select_one("h3 a")
            or article.find("a", href=True)
        )
        title = clean(title_el.get_text(" ")) if title_el else ""
        if not title:
            return None

        href = title_el.get("href", "") if title_el else ""
        href = urljoin(self.BASE_URL, href) if href else ""

        full_text = clean(article.get_text(" "))
        categories = [
            clean(a.get_text(" "))
            for a in article.select(".cat-links a, .entry-meta a[rel='category tag']")
        ]
        posted_text = self._posted_text(article, full_text)
        description = self._description(article, title)
        company = self._field_from_text(full_text, ["Company", "Source"])
        location = self._field_from_text(full_text, ["Location"])
        salary_text = self._field_from_text(full_text, ["Salary"])
        source_job_id = self._slug_from_url(href)

        combined = f"{title} {company} {location} {description} {' '.join(categories)}"
        return JobRecord(
            source=self.source_name,
            source_job_id=source_job_id,
            title=title,
            company=company,
            location=location,
            posted_text=posted_text,
            posted_date=parse_date(posted_text),
            salary_text=salary_text,
            description=description[:500],
            job_type=infer_job_type(combined),
            work_mode=infer_work_mode(combined),
            skills=extract_skills(combined),
            apply_email=extract_email(full_text),
            phone_or_whatsapp=extract_phone(full_text),
            apply_url=href,
            source_url=href,
            scraped_at=datetime.now(),
        )

    def _posted_text(self, article: Any, full_text: str) -> str:
        time_el = article.select_one("time")
        if time_el:
            return clean(time_el.get_text(" "))
        m = re.search(r"\b\d+\s*(?:minute|hour|day|week|month)s?\s+ago\b", full_text, re.I)
        if m:
            return m.group(0)
        return ""

    def _description(self, article: Any, title: str) -> str:
        summary = (
            article.select_one(".entry-summary")
            or article.select_one(".entry-content")
            or article.select_one("p")
        )
        text = clean(summary.get_text(" ")) if summary else clean(article.get_text(" "))
        text = re.sub(r"^Apply now\s*", "", text, flags=re.I)
        text = text.replace(title, "", 1).strip()
        return text

    def _field_from_text(self, text: str, labels: list[str]) -> str:
        for label in labels:
            pattern = rf"{label}\s*[:-]\s*([^|,\n]+?)(?=\s+(?:Apply|Deadline|Location|Company|Salary|Source)\s*[:-]|$)"
            m = re.search(pattern, text, re.I)
            if m:
                return clean(m.group(1))
        return ""

    def _slug_from_url(self, url: str) -> str:
        path = urlparse(url).path.strip("/")
        return path.split("/")[-1] if path else ""

    def _first_matching_keyword(self, record: JobRecord, keywords: list[str]) -> str:
        haystack = f"{record.title} {record.description} {record.skills}".lower()
        for keyword in keywords:
            if keyword.lower() in haystack:
                return keyword
        return ""

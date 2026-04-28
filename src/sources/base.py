from __future__ import annotations

import time
from abc import ABC, abstractmethod
from typing import Any

import requests
from tenacity import retry, stop_after_attempt, wait_fixed, retry_if_exception_type

from src.models import JobRecord
from src.utils.logging_utils import get_logger

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
}


class JobSource(ABC):
    source_name: str = "unknown"

    def __init__(self, cfg: dict[str, Any]) -> None:
        self.cfg = cfg
        self.rate_limit = cfg.get("rate_limit_seconds", 2)
        self.max_pages = cfg.get("max_pages", 5)
        self.timeout = cfg.get("timeout", 15)
        self.retry_attempts = cfg.get("retry_attempts", 3)
        self.logger = get_logger(self.source_name)
        self._session = requests.Session()
        self._session.headers.update(DEFAULT_HEADERS)

    def search(self, keywords: list[str], searched_role: str = "") -> list[JobRecord]:
        results: list[JobRecord] = []
        for kw in keywords:
            self.logger.info("[%s] Searching: '%s'", self.source_name, kw)
            try:
                records = self._search_keyword(kw, searched_role)
                self.logger.info(
                    "[%s] '%s' => %d records", self.source_name, kw, len(records)
                )
                results.extend(records)
            except Exception as exc:
                self.logger.error(
                    "[%s] Failed searching '%s': %s", self.source_name, kw, exc
                )
            time.sleep(self.rate_limit)
        return results

    @abstractmethod
    def _search_keyword(self, keyword: str, searched_role: str) -> list[JobRecord]:
        ...

    def _get(self, url: str, params: dict | None = None) -> requests.Response | None:
        try:
            resp = self._fetch(url, params)
            return resp
        except Exception as exc:
            self.logger.error("[%s] GET failed %s: %s", self.source_name, url, exc)
            return None

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_fixed(3),
        retry=retry_if_exception_type(requests.RequestException),
        reraise=True,
    )
    def _fetch(self, url: str, params: dict | None = None) -> requests.Response:
        resp = self._session.get(url, params=params, timeout=self.timeout)
        resp.raise_for_status()
        return resp

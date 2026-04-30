from __future__ import annotations

import hashlib
import re
from datetime import datetime
from pathlib import Path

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


_MESSAGE_START_RE = re.compile(
    r"^\[?(\d{1,2}[/-]\d{1,2}[/-]\d{2,4}),?\s+"
    r"(\d{1,2}:\d{2}(?::\d{2})?\s*(?:AM|PM|am|pm)?)\]?\s*"
    r"(?:[-–]\s*)?(?:[^:]{1,80}:\s*)?(.*)"
)


class WhatsAppExportSource(JobSource):
    source_name = "whatsapp_exports"

    def search(self, keywords: list[str], searched_role: str = "") -> list[JobRecord]:
        export_dir = Path(self.cfg.get("export_dir", "data/whatsapp"))
        if not export_dir.exists():
            self.logger.info("[whatsapp_exports] No export directory found: %s", export_dir)
            return []

        records: list[JobRecord] = []
        for path in sorted(export_dir.glob("*.txt")):
            records.extend(self._parse_file(path, keywords, searched_role))

        self.logger.info(
            "[whatsapp_exports] Role '%s': %d records from %s",
            searched_role, len(records), export_dir,
        )
        return records

    def _search_keyword(self, keyword: str, searched_role: str) -> list[JobRecord]:
        # Not used; search() reads local export files once per role.
        return []

    def _parse_file(
        self, path: Path, keywords: list[str], searched_role: str
    ) -> list[JobRecord]:
        try:
            raw = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            raw = path.read_text(encoding="utf-8-sig", errors="ignore")

        records: list[JobRecord] = []
        for posted_text, message in self._split_messages(raw):
            message = clean(message)
            if not self._looks_like_job(message):
                continue
            matched_keyword = self._first_matching_keyword(message, keywords)
            if not matched_keyword:
                continue
            title = self._extract_title(message, matched_keyword)
            source_url = self._extract_url(message) or self.cfg.get("channel_url", "")
            company = self._field_from_text(message, ["Company", "Organization", "Institute"])
            location = self._field_from_text(message, ["Location"])
            salary_text = self._field_from_text(message, ["Salary"])
            record_id = hashlib.md5(f"{path.name}:{posted_text}:{message[:120]}".encode()).hexdigest()

            records.append(
                JobRecord(
                    source=self.source_name,
                    source_job_id=record_id,
                    searched_role=searched_role,
                    matched_keyword=matched_keyword,
                    title=title,
                    company=company,
                    location=location,
                    posted_text=posted_text,
                    posted_date=parse_date(posted_text),
                    salary_text=salary_text,
                    description=message[:500],
                    job_type=infer_job_type(message),
                    work_mode=infer_work_mode(message),
                    skills=extract_skills(message),
                    apply_email=extract_email(message),
                    phone_or_whatsapp=extract_phone(message),
                    apply_url=source_url,
                    source_url=source_url,
                    scraped_at=datetime.now(),
                    notes=f"Imported from WhatsApp export file: {path.name}",
                )
            )

        return records

    def _split_messages(self, raw: str) -> list[tuple[str, str]]:
        messages: list[tuple[str, list[str]]] = []
        current_date = ""
        current_lines: list[str] = []

        for line in raw.splitlines():
            match = _MESSAGE_START_RE.match(line)
            if match:
                if current_lines:
                    messages.append((current_date, current_lines))
                current_date = match.group(1)
                current_lines = [match.group(3)]
            elif current_lines:
                current_lines.append(line)

        if current_lines:
            messages.append((current_date, current_lines))

        if not messages and raw.strip():
            messages.append(("", raw.splitlines()))

        return [(posted, "\n".join(lines)) for posted, lines in messages]

    def _looks_like_job(self, text: str) -> bool:
        lower = text.lower()
        job_terms = [
            "vacancy", "hiring", "we are looking", "apply", "send your cv",
            "intern", "trainee", "job", "career", "deadline",
        ]
        return any(term in lower for term in job_terms)

    def _first_matching_keyword(self, text: str, keywords: list[str]) -> str:
        lower = text.lower()
        for keyword in keywords:
            if keyword.lower() in lower:
                return keyword
        return ""

    def _extract_title(self, text: str, fallback: str) -> str:
        for raw_line in text.splitlines():
            line = clean(raw_line)
            if not line:
                continue
            line = re.sub(r"^[*#\-\s]+", "", line).strip()
            if len(line) > 120:
                continue
            if re.search(r"(vacancy|hiring|intern|engineer|developer|analyst|trainee|manager|executive)", line, re.I):
                return line
        return fallback

    def _field_from_text(self, text: str, labels: list[str]) -> str:
        for label in labels:
            m = re.search(rf"{label}\s*[:-]\s*([^\n|]+)", text, re.I)
            if m:
                return clean(m.group(1))
        return ""

    def _extract_url(self, text: str) -> str:
        m = re.search(r"https?://\S+", text)
        if not m:
            return ""
        return m.group(0).rstrip(").,]")

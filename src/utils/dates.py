from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Optional

from dateutil import parser as dateutil_parser


def parse_date(raw: str | None, reference: date | None = None) -> Optional[date]:
    if not raw:
        return None
    ref = reference or date.today()
    raw = raw.strip()

    lower = raw.lower()

    if "today" in lower:
        return ref
    if "yesterday" in lower:
        return ref - timedelta(days=1)

    m = re.search(r"(\d+)\s*(hour|hr|minute|min)s?\s*ago", lower)
    if m:
        return ref

    m = re.search(r"(\d+)\s*day[s]?\s*ago", lower)
    if m:
        return ref - timedelta(days=int(m.group(1)))

    m = re.search(r"(\d+)\s*week[s]?\s*ago", lower)
    if m:
        return ref - timedelta(weeks=int(m.group(1)))

    m = re.search(r"(\d+)\s*month[s]?\s*ago", lower)
    if m:
        return ref - timedelta(days=int(m.group(1)) * 30)

    try:
        parsed = dateutil_parser.parse(raw, default=datetime(ref.year, ref.month, ref.day))
        return parsed.date()
    except Exception:
        return None


def format_date(d: date | None) -> str:
    if d is None:
        return ""
    return d.strftime("%Y-%m-%d")

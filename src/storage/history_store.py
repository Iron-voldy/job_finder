from __future__ import annotations

import json
from datetime import date
from pathlib import Path
from typing import Optional

from src.models import JobRecord
from src.utils.logging_utils import get_logger

logger = get_logger("history_store")


def _history_path(history_dir: str, run_date: date) -> Path:
    return Path(history_dir) / f"jobs_{run_date}.json"


def save_history(
    records: list[JobRecord],
    history_dir: str = "data/history",
    run_date: date | None = None,
) -> str:
    run_date = run_date or date.today()
    path = Path(history_dir)
    path.mkdir(parents=True, exist_ok=True)

    file_path = _history_path(history_dir, run_date)
    data = [r.to_dict() for r in records]

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    logger.info("History saved: %s (%d records)", file_path, len(records))
    return str(file_path)


def load_previous(
    history_dir: str = "data/history",
    run_date: date | None = None,
) -> list[JobRecord]:
    """Load records from the most recent previous run (before run_date)."""
    run_date = run_date or date.today()
    path = Path(history_dir)
    if not path.exists():
        return []

    history_files = sorted(path.glob("jobs_*.json"), reverse=True)
    today_file = _history_path(history_dir, run_date)

    for f in history_files:
        if f == today_file:
            continue
        try:
            with open(f, "r", encoding="utf-8") as fp:
                data = json.load(fp)
            records = [JobRecord(**row) for row in data]
            logger.info("Loaded %d previous records from %s", len(records), f.name)
            return records
        except Exception as exc:
            logger.warning("Could not load history file %s: %s", f, exc)

    return []

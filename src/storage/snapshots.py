from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from src.utils.logging_utils import get_logger

logger = get_logger("snapshots")


def save_snapshot(
    data: list[dict],
    source: str,
    keyword: str,
    raw_dir: str = "data/raw",
) -> str:
    path = Path(raw_dir)
    path.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    safe_kw = keyword.replace(" ", "_").replace("/", "_")[:40]
    filename = f"{ts}_{source}_{safe_kw}.json"
    file_path = path / filename

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    logger.debug("Snapshot saved: %s (%d records)", file_path, len(data))
    return str(file_path)


def save_processed(
    data: list[dict],
    label: str = "processed",
    processed_dir: str = "data/processed",
) -> str:
    path = Path(processed_dir)
    path.mkdir(parents=True, exist_ok=True)

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{ts}_{label}.json"
    file_path = path / filename

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, default=str)

    logger.info("Processed data saved: %s (%d records)", file_path, len(data))
    return str(file_path)

from __future__ import annotations

import hashlib
from typing import Any

from rapidfuzz import fuzz

from src.models import JobRecord
from src.utils.text import normalize_for_compare
from src.utils.logging_utils import get_logger

logger = get_logger("dedupe")


def build_duplicate_key(record: JobRecord) -> str:
    """Layer 1: exact identity key using source + job_id."""
    if record.source and record.source_job_id:
        raw = f"{record.source}::{record.source_job_id}"
        return hashlib.md5(raw.encode()).hexdigest()
    return ""


def build_fuzzy_key(record: JobRecord) -> str:
    """Layer 2: fuzzy key from normalized title+company+location."""
    parts = [
        normalize_for_compare(record.title),
        normalize_for_compare(record.company),
        normalize_for_compare(record.location),
    ]
    combined = "||".join(parts)
    return combined


def deduplicate(records: list[JobRecord], fuzzy_threshold: int = 85) -> list[JobRecord]:
    """
    Two-layer deduplication.
    Layer 1: exact source identity (source + source_job_id).
    Layer 2: fuzzy match on title + company + location.
    Returns deduplicated list, keeping the record with the highest score.
    """
    # Assign duplicate keys
    for rec in records:
        rec.duplicate_key = build_duplicate_key(rec) or build_fuzzy_key(rec)

    # Layer 1: group by exact key
    exact_groups: dict[str, list[JobRecord]] = {}
    fuzzy_pool: list[JobRecord] = []

    for rec in records:
        exact_key = build_duplicate_key(rec)
        if exact_key:
            exact_groups.setdefault(exact_key, []).append(rec)
        else:
            fuzzy_pool.append(rec)

    # merge exact groups (keep highest score)
    merged: list[JobRecord] = []
    for group in exact_groups.values():
        best = max(group, key=lambda r: r.score)
        merged.append(best)

    # Layer 2: fuzzy deduplication on remaining pool
    deduped_fuzzy = _fuzzy_dedupe(fuzzy_pool, fuzzy_threshold)
    merged.extend(deduped_fuzzy)

    before = len(records)
    after = len(merged)
    logger.info("Deduplication: %d => %d records (removed %d)", before, after, before - after)

    return merged


def _fuzzy_dedupe(records: list[JobRecord], threshold: int) -> list[JobRecord]:
    if not records:
        return []

    fuzzy_keys = [build_fuzzy_key(r) for r in records]
    kept_indices: list[int] = []
    dropped: set[int] = set()

    for i in range(len(records)):
        if i in dropped:
            continue
        kept_indices.append(i)
        for j in range(i + 1, len(records)):
            if j in dropped:
                continue
            ratio = fuzz.token_sort_ratio(fuzzy_keys[i], fuzzy_keys[j])
            if ratio >= threshold:
                dropped.add(j)
                logger.debug(
                    "Fuzzy dup removed: '%s' ~ '%s' (ratio %d)",
                    records[i].title,
                    records[j].title,
                    ratio,
                )

    return [records[i] for i in kept_indices]

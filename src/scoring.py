from __future__ import annotations

from datetime import date, timedelta
from typing import Any

from rapidfuzz import fuzz

from src.models import JobRecord
from src.utils.text import normalize_for_compare
from src.utils.logging_utils import get_logger

logger = get_logger("scoring")

DEFAULT_WEIGHTS = {
    "exact_title_match": 35,
    "related_title_match": 20,
    "skill_overlap": 20,
    "fresh_posting_days": 7,
    "fresh_posting_score": 10,
    "direct_apply_score": 10,
    "complete_metadata_score": 5,
}


def score_records(
    records: list[JobRecord],
    expansion: dict[str, list[str]],
    weights: dict[str, Any] | None = None,
) -> list[JobRecord]:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    today = date.today()

    for rec in records:
        rec.score = _score_record(rec, expansion, w, today)

    records.sort(key=lambda r: r.score, reverse=True)
    logger.info("Scoring complete. Top score: %.1f", records[0].score if records else 0)
    return records


def _score_record(
    rec: JobRecord,
    expansion: dict[str, list[str]],
    w: dict[str, Any],
    today: date,
) -> float:
    score = 0.0
    title_norm = normalize_for_compare(rec.title)

    # Determine which keyword list to compare against
    role_keywords = expansion.get(rec.searched_role, [rec.matched_keyword])
    searched_norm = normalize_for_compare(rec.searched_role)

    # --- Exact title match ---
    if fuzz.token_sort_ratio(title_norm, searched_norm) >= 90:
        score += w["exact_title_match"]
    else:
        # --- Related title match ---
        best_ratio = max(
            (fuzz.token_sort_ratio(title_norm, normalize_for_compare(kw)) for kw in role_keywords),
            default=0,
        )
        if best_ratio >= 70:
            score += w["related_title_match"] * (best_ratio / 100)

    # --- Skill overlap ---
    if rec.skills:
        all_skills_text = " ".join(role_keywords).lower()
        rec_skills = [s.strip().lower() for s in rec.skills.split(",") if s.strip()]
        matched = sum(1 for s in rec_skills if s in all_skills_text)
        if rec_skills:
            overlap_ratio = matched / len(rec_skills)
            score += w["skill_overlap"] * overlap_ratio

    # --- Freshness ---
    if rec.posted_date:
        delta = (today - rec.posted_date).days
        if delta <= w.get("fresh_posting_days", 7):
            score += w["fresh_posting_score"]
        elif delta <= 30:
            score += w["fresh_posting_score"] * 0.5

    # --- Direct apply path ---
    if rec.apply_email or (rec.apply_url and "apply" in rec.apply_url.lower()):
        score += w["direct_apply_score"]

    # --- Complete metadata ---
    completeness_fields = [rec.company, rec.location, rec.description, rec.posted_date]
    filled = sum(1 for f in completeness_fields if f)
    score += w["complete_metadata_score"] * (filled / len(completeness_fields))

    # --- Internship suitability bonus ---
    searched_lower = rec.searched_role.lower()
    title_lower = rec.title.lower()
    if ("junior" in searched_lower or "intern" in searched_lower) and (
        "junior" in title_lower or "intern" in title_lower or "trainee" in title_lower
    ):
        score += 5.0

    return round(score, 2)

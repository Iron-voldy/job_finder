from __future__ import annotations

import math
from datetime import date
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
    "priority": {
        "work_from_home_score": 40,
        "hybrid_score": 30,
        "near_malabe_score": 25,
        "near_malabe_radius_km": 10,
        "company_review_max_score": 15,
        "company_review_good_rating": 3.5,
        "company_review_match_threshold": 85,
        "company_reviews": {},
    },
}

MALABE_COORDS = (6.9061, 79.9696)

LOCATION_COORDS = {
    "malabe": ("Malabe", 6.9061, 79.9696),
    "kaduwela": ("Kaduwela", 6.9350, 79.9842),
    "battaramulla": ("Battaramulla", 6.9039, 79.9174),
    "baththaramulla": ("Battaramulla", 6.9039, 79.9174),
    "kadawatha": ("Kadawatha", 7.0008, 79.9500),
    "thalangama": ("Thalangama", 6.9026, 79.9302),
    "koswatta": ("Koswatta", 6.9065, 79.9362),
    "pelawatte": ("Pelawatte", 6.8898, 79.9296),
    "thalawathugoda": ("Thalawathugoda", 6.8757, 79.9411),
    "akurugoda": ("Akurugoda", 6.8860, 79.9324),
    "rajagiriya": ("Rajagiriya", 6.9096, 79.8957),
    "athurugiriya": ("Athurugiriya", 6.8731, 79.9999),
    "hokandara": ("Hokandara", 6.8769, 79.9647),
    "pannipitiya": ("Pannipitiya", 6.8462, 79.9448),
}

REMOTE_TERMS = (
    "remote",
    "work from home",
    "work-from-home",
    "wfh",
    "home based",
    "home-based",
    "fully remote",
)
HYBRID_TERMS = ("hybrid", "part remote", "partly remote")


def score_records(
    records: list[JobRecord],
    expansion: dict[str, list[str]],
    weights: dict[str, Any] | None = None,
) -> list[JobRecord]:
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    today = date.today()

    for rec in records:
        relevance_score = _score_record(rec, expansion, w, today)
        priority_score, priority_notes = _personal_priority(rec, w.get("priority", {}))
        rec.priority_score = priority_score
        rec.priority_notes = "; ".join(priority_notes)
        rec.score = round(relevance_score + priority_score, 2)

    records.sort(key=lambda r: (r.score, r.priority_score), reverse=True)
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


def _personal_priority(rec: JobRecord, priority_cfg: dict[str, Any]) -> tuple[float, list[str]]:
    cfg = {**DEFAULT_WEIGHTS["priority"], **(priority_cfg or {})}
    score = 0.0
    notes: list[str] = []

    work_text = " ".join(
        [rec.work_mode, rec.title, rec.location, rec.description, rec.job_type]
    ).lower()

    if any(term in work_text for term in REMOTE_TERMS):
        score += float(cfg.get("work_from_home_score", 40))
        notes.append("Work from home / remote")
    elif any(term in work_text for term in HYBRID_TERMS):
        score += float(cfg.get("hybrid_score", 30))
        notes.append("Hybrid")

    location_score, location_note = _near_malabe_priority(rec.location, cfg)
    if location_score:
        score += location_score
        notes.append(location_note)

    review_score, review_note, rating = _company_review_priority(rec.company, cfg)
    if rating is not None:
        rec.company_review_rating = rating
    if review_score:
        score += review_score
        notes.append(review_note)
    elif review_note:
        notes.append(review_note)

    return round(score, 2), notes


def _near_malabe_priority(location: str, cfg: dict[str, Any]) -> tuple[float, str]:
    if not location:
        return 0.0, ""

    location_norm = _simple_norm(location)
    radius_km = float(cfg.get("near_malabe_radius_km", 10))
    near_score = float(cfg.get("near_malabe_score", 25))

    for alias, (display, lat, lon) in LOCATION_COORDS.items():
        if alias in location_norm:
            distance = _distance_km(MALABE_COORDS[0], MALABE_COORDS[1], lat, lon)
            priority_aliases = {
                "malabe",
                "kaduwela",
                "battaramulla",
                "baththaramulla",
                "kadawatha",
            }
            if distance <= radius_km or alias in priority_aliases:
                return near_score, f"Near Malabe area: {display} ({distance:.1f} km)"

    return 0.0, ""


def _company_review_priority(
    company: str,
    cfg: dict[str, Any],
) -> tuple[float, str, float | None]:
    if not company:
        return 0.0, "", None

    reviews = cfg.get("company_reviews") or {}
    if not isinstance(reviews, dict):
        return 0.0, "", None

    company_norm = normalize_for_compare(company)
    threshold = int(cfg.get("company_review_match_threshold", 85))
    best_name = ""
    best_ratio = 0
    best_rating: float | None = None

    for name, review_data in reviews.items():
        ratio = fuzz.token_sort_ratio(company_norm, normalize_for_compare(str(name)))
        if ratio <= best_ratio:
            continue
        rating = _extract_review_rating(review_data)
        if rating is None:
            continue
        best_name = str(name)
        best_ratio = ratio
        best_rating = rating

    if best_rating is None or best_ratio < threshold:
        return 0.0, "", None

    max_score = float(cfg.get("company_review_max_score", 15))
    good_rating = float(cfg.get("company_review_good_rating", 3.5))
    note = f"Company review: {best_name} {best_rating:.1f}/5"
    if best_rating < good_rating:
        return 0.0, note, best_rating

    return round(max_score * (best_rating / 5), 2), note, best_rating


def _extract_review_rating(review_data: Any) -> float | None:
    if isinstance(review_data, dict):
        review_data = review_data.get("rating")
    try:
        rating = float(review_data)
    except (TypeError, ValueError):
        return None
    if 0 <= rating <= 5:
        return rating
    return None


def _distance_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_km = 6371.0
    d_lat = math.radians(lat2 - lat1)
    d_lon = math.radians(lon2 - lon1)
    a = (
        math.sin(d_lat / 2) ** 2
        + math.cos(math.radians(lat1))
        * math.cos(math.radians(lat2))
        * math.sin(d_lon / 2) ** 2
    )
    return earth_radius_km * 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))


def _simple_norm(text: str) -> str:
    return " ".join(normalize_for_compare(text).split())

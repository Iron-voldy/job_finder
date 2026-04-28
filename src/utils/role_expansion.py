from __future__ import annotations

from src.config import get_config
from src.utils.logging_utils import get_logger

logger = get_logger("role_expansion")


def expand_roles(roles: list[str]) -> dict[str, list[str]]:
    """Return {original_role: [keyword1, keyword2, ...]} for each role."""
    cfg = get_config()
    aliases = cfg.role_aliases

    result: dict[str, list[str]] = {}

    for role in roles:
        role = role.strip()
        if not role:
            continue

        keywords: list[str] = [role]

        # exact alias match
        if role in aliases:
            keywords = list(aliases[role])
        else:
            # case-insensitive search
            lower = role.lower()
            for key, vals in aliases.items():
                if key.lower() == lower:
                    keywords = list(vals)
                    break
            else:
                # partial match: check if role words appear in any alias key
                role_words = set(lower.split())
                for key, vals in aliases.items():
                    key_words = set(key.lower().split())
                    if role_words & key_words:
                        for v in vals:
                            if v not in keywords:
                                keywords.append(v)

        # always include the original role if not already present
        if role not in keywords:
            keywords.insert(0, role)

        result[role] = keywords
        logger.debug("Role '%s' expanded to %d keywords", role, len(keywords))

    return result


def all_keywords(expansion: dict[str, list[str]]) -> list[str]:
    """Flat deduplicated list of all keywords across all roles."""
    seen: set[str] = set()
    out: list[str] = []
    for kws in expansion.values():
        for kw in kws:
            if kw not in seen:
                seen.add(kw)
                out.append(kw)
    return out

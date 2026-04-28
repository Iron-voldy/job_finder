from __future__ import annotations

import sys


def prompt_roles() -> list[str]:
    """Prompt user for job roles and return a cleaned list."""
    print("\n" + "=" * 60)
    print("  Sri Lanka Job Finder")
    print("=" * 60)
    print("\nEnter job roles to search for, separated by commas.")
    print("Example: AI Engineer, Junior AI Engineer, Data Scientist\n")

    try:
        raw = input("Enter job roles: ").strip()
    except (EOFError, KeyboardInterrupt):
        print("\nAborted.")
        sys.exit(0)

    if not raw:
        print("No roles entered. Exiting.")
        sys.exit(0)

    roles = [r.strip() for r in raw.split(",") if r.strip()]
    if not roles:
        print("No valid roles found. Exiting.")
        sys.exit(0)

    print(f"\nSearching for {len(roles)} role(s):")
    for r in roles:
        print(f"  - {r}")
    print()

    return roles


def prompt_roles_from_args(args: list[str]) -> list[str]:
    """Parse roles from CLI arguments (comma-joined)."""
    raw = " ".join(args).strip()
    roles = [r.strip() for r in raw.split(",") if r.strip()]
    return roles


def confirm(message: str) -> bool:
    try:
        ans = input(f"{message} [y/N]: ").strip().lower()
        return ans in ("y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False

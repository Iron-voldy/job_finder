from __future__ import annotations

import os
from pathlib import Path


def find_chromium_exe() -> str | None:
    """Find the Playwright Chromium executable on Windows."""
    playwright_dir = Path(os.environ.get("LOCALAPPDATA", "")) / "ms-playwright"
    if not playwright_dir.exists():
        return None

    # Check both the headless-shell and full chromium layouts
    candidates = [
        *sorted(playwright_dir.glob("chromium_headless_shell-*/chrome-headless-shell-win64/chrome-headless-shell.exe"), reverse=True),
        *sorted(playwright_dir.glob("chromium-*/chrome-win64/chrome.exe"), reverse=True),
        *sorted(playwright_dir.glob("chromium-*/chrome-win/chrome.exe"), reverse=True),
    ]
    for path in candidates:
        if path.exists():
            return str(path)
    return None


def get_launch_kwargs() -> dict:
    """Return kwargs for playwright browser.launch() with correct executable."""
    exe = find_chromium_exe()
    kwargs: dict = {"headless": True}
    if exe:
        kwargs["executable_path"] = exe
    return kwargs

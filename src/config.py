from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).parent.parent
CONFIG_DIR = ROOT / "config"


def _load_yaml(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _load_json(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


class Config:
    def __init__(self) -> None:
        self._sources_cfg = _load_yaml(CONFIG_DIR / "sources.yaml")
        self._role_aliases = _load_json(CONFIG_DIR / "role_aliases.json")

    @property
    def sources(self) -> dict[str, Any]:
        return self._sources_cfg.get("sources", {})

    @property
    def scoring(self) -> dict[str, Any]:
        return self._sources_cfg.get("scoring", {})

    @property
    def deduplication(self) -> dict[str, Any]:
        return self._sources_cfg.get("deduplication", {})

    @property
    def output(self) -> dict[str, Any]:
        return self._sources_cfg.get("output", {})

    @property
    def logging_cfg(self) -> dict[str, Any]:
        return self._sources_cfg.get("logging", {})

    @property
    def role_aliases(self) -> dict[str, list[str]]:
        return self._role_aliases

    def source_cfg(self, key: str) -> dict[str, Any]:
        return self.sources.get(key, {})


_config: Config | None = None


def get_config() -> Config:
    global _config
    if _config is None:
        _config = Config()
    return _config

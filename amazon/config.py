"""Settings and test data for the Amazon.in suite."""
from __future__ import annotations

import json
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

import yaml

AMAZON_DIR = Path(__file__).resolve().parent
ROOT_DIR = AMAZON_DIR.parent


@dataclass(frozen=True)
class AmazonSettings:
    base_url: str
    storage_state: Path
    action_timeout_ms: int
    navigation_timeout_ms: int
    assertion_timeout_ms: int
    captcha_wait_seconds: int
    order_guard_pattern: str


@lru_cache(maxsize=None)
def amazon_settings() -> AmazonSettings:
    raw = yaml.safe_load((AMAZON_DIR / "settings.yaml").read_text(encoding="utf-8"))
    return AmazonSettings(
        base_url=raw["base_url"].rstrip("/"),
        storage_state=ROOT_DIR / raw["storage_state"],
        action_timeout_ms=int(raw["action_timeout_ms"]),
        navigation_timeout_ms=int(raw["navigation_timeout_ms"]),
        assertion_timeout_ms=int(raw["assertion_timeout_ms"]),
        captcha_wait_seconds=int(raw["captcha_wait_seconds"]),
        order_guard_pattern=raw["order_guard_pattern"],
    )


@lru_cache(maxsize=None)
def amazon_data() -> dict:
    return json.loads((AMAZON_DIR / "test_data.json").read_text(encoding="utf-8"))

"""Loads environment configuration from config/settings.yaml, with env-var overrides."""
from __future__ import annotations

import logging
import os
from dataclasses import dataclass
from pathlib import Path

import yaml
from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parent.parent
SETTINGS_FILE = ROOT_DIR / "config" / "settings.yaml"

log = logging.getLogger("ecom.config")

load_dotenv(ROOT_DIR / ".env")  # optional local overrides; never committed


@dataclass(frozen=True)
class Timeouts:
    action: int
    navigation: int
    assertion: int


@dataclass(frozen=True)
class Settings:
    env: str
    base_url: str
    api_base_url: str
    timeouts: Timeouts
    blocked_hosts_pattern: str


def load_settings(env: str | None = None) -> Settings:
    with SETTINGS_FILE.open(encoding="utf-8") as fh:
        raw = yaml.safe_load(fh)

    env_name = env or os.getenv("ENV") or raw["default_env"]
    environments = raw["environments"]
    if env_name not in environments:
        raise ValueError(f"Unknown environment '{env_name}'. Available: {', '.join(environments)}")
    env_cfg = environments[env_name]
    t = raw["timeouts_ms"]

    for var in ("BASE_URL", "API_BASE_URL", "ACTION_TIMEOUT_MS", "NAVIGATION_TIMEOUT_MS", "ASSERTION_TIMEOUT_MS"):
        if os.getenv(var):
            log.warning("%s=%s from the environment overrides the '%s' settings", var, os.getenv(var), env_name)

    return Settings(
        env=env_name,
        base_url=os.getenv("BASE_URL", env_cfg["base_url"]).rstrip("/"),
        api_base_url=os.getenv("API_BASE_URL", env_cfg["api_base_url"]).rstrip("/"),
        timeouts=Timeouts(
            action=int(os.getenv("ACTION_TIMEOUT_MS", t["action"])),
            navigation=int(os.getenv("NAVIGATION_TIMEOUT_MS", t["navigation"])),
            assertion=int(os.getenv("ASSERTION_TIMEOUT_MS", t["assertion"])),
        ),
        blocked_hosts_pattern=raw["blocked_hosts_pattern"],
    )

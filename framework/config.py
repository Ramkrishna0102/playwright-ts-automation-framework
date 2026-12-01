"""Environment config loader: picks config/<ENV>.yaml (default: dev).

Usage:  ENV=staging pytest      (or)   pytest --env staging
Any value can be overridden by an environment variable, e.g. BASE_URL=...
"""
import os
from dataclasses import dataclass
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Config:
    env: str
    base_url: str
    timeout: float
    max_response_ms: int
    admin_user: str
    admin_password: str
    viewer_user: str
    viewer_password: str
    booker_url: str
    ui_url: str
    retries: int


def load_config(env: str | None = None) -> Config:
    env = env or os.getenv("ENV", "dev")
    path = ROOT / "config" / f"{env}.yaml"
    if not path.exists():
        raise FileNotFoundError(f"No config for env '{env}' at {path}")
    raw = yaml.safe_load(path.read_text())
    # environment variables win over the yaml file (useful for CI secrets)
    for key in list(raw):
        if os.getenv(key.upper()):
            raw[key] = type(raw[key])(os.environ[key.upper()])
    return Config(env=env, **raw)

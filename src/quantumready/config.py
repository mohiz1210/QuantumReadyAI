"""Explicit local configuration loading; secret values are never logged."""

import os
from pathlib import Path

from dotenv import load_dotenv


def load_config(env_file: Path) -> None:
    # Never search parent directories or a target repository for environment files.
    load_dotenv(env_file, override=False)


def required(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value or "YOUR-DATABASE-PASSWORD" in value:
        raise ValueError(f"Configure {name} in the local environment first.")
    return value

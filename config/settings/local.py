"""Local settings with project-root defaults and shell overrides."""

from pathlib import Path

from .base import settings_for
from .local_env import read_local_env

globals().update(settings_for(defaults=read_local_env(Path(__file__).resolve().parents[2] / ".env")))

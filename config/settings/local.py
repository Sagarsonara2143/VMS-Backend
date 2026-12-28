"""Local settings with project-root defaults and shell overrides."""

from pathlib import Path

from django.dispatch import receiver
from django.utils.autoreload import autoreload_started

from .base import settings_for
from .local_env import read_local_env

_PROJECT_ROOT = Path(__file__).resolve().parents[2]
globals().update(settings_for(defaults=read_local_env(_PROJECT_ROOT / ".env")))


@receiver(autoreload_started)
def watch_local_settings(sender, **kwargs) -> None:
    """Restart the development process when local configuration changes."""
    sender.watch_dir(_PROJECT_ROOT, ".env")

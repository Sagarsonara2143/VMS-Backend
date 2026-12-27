"""Django settings for the production environment."""

from .base import settings_for

globals().update(settings_for(production=True))

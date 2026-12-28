"""Django settings for the test environment."""

from .base import settings_for

globals().update(settings_for(production=False))
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"

"""Select Gmail SMTP, a local catcher or a development console preview."""

import sys
from collections.abc import Mapping

from django.core.exceptions import ImproperlyConfigured, ValidationError
from django.core.validators import validate_email


CONSOLE_BACKEND = "django.core.mail.backends.console.EmailBackend"


def mail_settings(environment: Mapping[str, str], *, production: bool = False) -> dict[str, object]:
    mode = environment.get("VMS_EMAIL_MODE", "local").strip().lower()
    if mode == "console":
        if production or not sys.stdout.isatty():
            raise ImproperlyConfigured(
                "Console email requires an interactive development terminal."
            )
        return {
            "EMAIL_BACKEND": CONSOLE_BACKEND,
            "DEFAULT_FROM_EMAIL": "no-reply@vms.invalid",
        }
    if mode == "local":
        return {
            "EMAIL_HOST": "127.0.0.1",
            "EMAIL_PORT": 1025,
            "EMAIL_TIMEOUT": 3,
            "DEFAULT_FROM_EMAIL": "no-reply@vms.invalid",
        }
    if mode not in {"smtp", "gmail"}:
        raise ImproperlyConfigured("VMS_EMAIL_MODE must be smtp, gmail, local or console.")

    sender = environment.get("EMAIL_HOST_USER", "").strip()
    try:
        validate_email(sender)
    except ValidationError:
        raise ImproperlyConfigured("Provide a valid EMAIL_HOST_USER for Gmail.") from None
    password = environment.get("EMAIL_HOST_PASSWORD", "").replace(" ", "")
    if len(password) != 16 or not password.isascii() or not password.isalnum():
        raise ImproperlyConfigured("Set EMAIL_HOST_PASSWORD to a Google App Password.")
    return {
        "EMAIL_BACKEND": "django.core.mail.backends.smtp.EmailBackend",
        "EMAIL_HOST": "smtp.gmail.com",
        "EMAIL_PORT": 587,
        "EMAIL_USE_TLS": True,
        "EMAIL_USE_SSL": False,
        "EMAIL_TIMEOUT": 5,
        "EMAIL_HOST_USER": sender,
        "EMAIL_HOST_PASSWORD": password,
        "DEFAULT_FROM_EMAIL": f"VMS Support <{sender}>",
    }

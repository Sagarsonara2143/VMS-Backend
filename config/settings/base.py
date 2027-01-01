"""Shared settings builder. No environment files are loaded implicitly."""

import os
from collections import ChainMap
from collections.abc import Mapping
from datetime import timedelta
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .mail import mail_settings
from .payments import payment_settings


def settings_for(
    *, production: bool = False, defaults: Mapping[str, str] | None = None
) -> dict[str, object]:
    """Use explicit process settings before local development defaults."""
    environment = ChainMap(os.environ, defaults or {})

    def required(name: str) -> str:
        value = environment.get(name)
        if not value or not value.strip():
            raise ImproperlyConfigured(f"Missing required setting {name}")
        return value

    hosts = required("DJANGO_ALLOWED_HOSTS") if production else "localhost,127.0.0.1"
    allowed_hosts = [host.strip() for host in hosts.split(",") if host.strip()]
    if not allowed_hosts or "*" in allowed_hosts:
        raise ImproperlyConfigured("Set explicit Django hosts")
    port = environment.get("POSTGRES_PORT", "5432")
    if not port.isascii() or not port.isdigit() or len(port) > 5 or not 1 <= int(port) <= 65535:
        raise ImproperlyConfigured("Invalid POSTGRES_PORT")
    origin = environment.get("VMS_FRONTEND_ORIGIN", "http://localhost:5173")
    if not production and origin not in {"http://localhost:5173", "http://127.0.0.1:5173"}:
        raise ImproperlyConfigured("Use a trusted local VMS_FRONTEND_ORIGIN")
    billing = not production
    staff_mfa = environment.get("VMS_REQUIRE_STAFF_MFA", "false").lower()
    if staff_mfa not in {"true", "false"}:
        raise ImproperlyConfigured("Invalid VMS_REQUIRE_STAFF_MFA")
    payments = payment_settings(environment, production=production, billing=billing)
    result = {
        **payments,
        "LOGGING": {
            "version": 1,
            "disable_existing_loggers": False,
            "handlers": {"invitation_audit": {"class": "logging.StreamHandler"}},
            "loggers": {
                "src.tenant_app.services.invitation": {
                    "handlers": ["invitation_audit"], "level": "INFO", "propagate": False,
                },
            },
        },
        "BILLING_ENABLED": billing,
        "REGISTRATION_REQUIRES_APPROVAL": production,
        "PRIVATE_UPLOAD_ROOT": Path(__file__).resolve().parents[2] / "private_uploads",
        "VMS_MFA_KEY": environment.get("VMS_MFA_KEY", ""),
        "REQUIRE_STAFF_MFA": staff_mfa == "true",
        "FRONTEND_ORIGIN": origin,
        "PASSWORD_RESET_TIMEOUT": 1800,
        "TEMPLATES": [{
            "BACKEND": "django.template.backends.django.DjangoTemplates",
            "DIRS": [Path(__file__).resolve().parents[2] / "templates"],
        }],
        **mail_settings(environment, production=production),
        "SECRET_KEY": required("DJANGO_SECRET_KEY"),
        "DEBUG": False,
        "ALLOWED_HOSTS": allowed_hosts,
        "ROOT_URLCONF": "config.urls",
        "WSGI_APPLICATION": "config.wsgi.application",
        "ASGI_APPLICATION": "config.asgi.application",
        "INSTALLED_APPS": [
            "django.contrib.auth",
            "django.contrib.contenttypes",
            "rest_framework",
            "src.user_app",
            "src.tenant_app",
            "src.billing_app",
            "src.role_app",
            "src.organization_app",
            "src.gate_app",
            "src.privacy_app",
            "src.visitor_app",
            "src.induction_app",
        ],
        "MIDDLEWARE": [
            "common.middleware.correlation.request_id",
            "django.middleware.security.SecurityMiddleware",
            "django.middleware.common.CommonMiddleware",
            "django.middleware.csrf.CsrfViewMiddleware",
            "django.middleware.clickjacking.XFrameOptionsMiddleware",
        ],
        "AUTH_USER_MODEL": "user_app.User",
        "AUTH_PASSWORD_VALIDATORS": [
            {"NAME": f"django.contrib.auth.password_validation.{validator}"}
            for validator in (
                "UserAttributeSimilarityValidator",
                "MinimumLengthValidator",
                "CommonPasswordValidator",
                "NumericPasswordValidator",
            )
        ],
        "DATABASES": {
            "default": {
                "ENGINE": "django.db.backends.postgresql",
                "NAME": required("POSTGRES_DB"),
                "USER": required("POSTGRES_USER"),
                "PASSWORD": required("POSTGRES_PASSWORD"),
                "HOST": required("POSTGRES_HOST"),
                "PORT": port,
                "OPTIONS": {"connect_timeout": 3},
            }
        },
        "BROWSER_AUTH_ENABLED": not production,
        "SIMPLE_JWT": {
            "ISSUER": "vms-backend",
            "AUDIENCE": "vms-browser",
            "ACCESS_TOKEN_LIFETIME": timedelta(minutes=15),
            "REFRESH_TOKEN_LIFETIME": timedelta(days=7),
        },
        "REST_FRAMEWORK": {
            "EXCEPTION_HANDLER": "common.exceptions.handler.api_exception_handler",
            "DEFAULT_AUTHENTICATION_CLASSES": (
                ["src.user_app.authentication.SessionAuthentication"] if not production else []
            ),
            "DEFAULT_THROTTLE_RATES": {
                "employee_import": "10/hour",
                "gate_registration": "60/min",
                "anon": "10/min", "recovery": "5/min", "factor": "10/min",
                "stripe_checkout": "10/hour", "billing_offers": "30/min", "registration_send": "5/hour",
                "company_invitation": "20/hour",
                "registration_verify": "10/min", "registration_code": "30/min", "registration_resume": "5/hour",
            },
            "NUM_PROXIES": 0,
            "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.IsAuthenticated"],
            "DEFAULT_RENDERER_CLASSES": ["common.responses.ApiJSONRenderer"],
            "DEFAULT_PARSER_CLASSES": ["rest_framework.parsers.JSONParser"],
        },
        "USE_TZ": True,
        "TIME_ZONE": "UTC",
        "DEFAULT_AUTO_FIELD": "django.db.models.BigAutoField",
        "SECURE_SSL_REDIRECT": production,
        "CSRF_FAILURE_VIEW": "common.exceptions.handler.csrf_failure",
        "CSRF_COOKIE_SECURE": production,
        "SESSION_COOKIE_SECURE": production,
    }
    return result

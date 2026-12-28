"""Local Stripe sandbox uses the normal restricted Django connection."""

from collections.abc import Mapping
from importlib.util import find_spec

from django.core.exceptions import ImproperlyConfigured


def payment_settings(environment: Mapping[str, str], *, production: bool, billing: bool) -> dict:
    key = environment.get("STRIPE_SECRET_KEY", "").strip()
    secret = environment.get("STRIPE_WEBHOOK_SECRET", "").strip()
    if not key:
        return {"STRIPE_ENABLED": False, "STRIPE_WEBHOOK_SECRET": ""}
    if production or not billing or not key.startswith("sk_test_"):
        raise ImproperlyConfigured("Only a development Stripe sandbox key is supported.")
    if not find_spec("stripe"):
        raise ImproperlyConfigured("Stripe SDK required. See docs/contracts/stripe.md.")
    if secret and not secret.startswith("whsec_"):
        raise ImproperlyConfigured("Invalid optional Stripe webhook configuration.")
    return {
        "STRIPE_ENABLED": True,
        "STRIPE_SECRET_KEY": key,
        "STRIPE_WEBHOOK_SECRET": secret,
    }

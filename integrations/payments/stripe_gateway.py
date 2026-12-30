"""Stripe sandbox boundary. Never persist or log credentials or Checkout URLs."""

import json
import time
from urllib.parse import urlsplit

from django.conf import settings

from src.billing_app.exception import BillingUnavailable, InvalidPaymentEvent

TIMEOUT_SECONDS = 4
SIGNATURE_WINDOW = 300


def _client():
    import stripe

    return stripe.StripeClient(
        settings.STRIPE_SECRET_KEY, http_client=stripe.RequestsClient(timeout=TIMEOUT_SECONDS),
        max_network_retries=0,
    )


def checkout_session(*, order: str, name: str, currency: str, amount: int, interval: str, email: str = "") -> dict:
    """Retry a single reservation with the same server-owned idempotency key."""
    import stripe

    origin = settings.FRONTEND_ORIGIN
    try:
        result = _client().v1.checkout.sessions.create({
            **({"customer_email": email} if email else {}),
            "mode": "subscription", "client_reference_id": order,
            "subscription_data": {"metadata": {"vms_order": order}},
            "line_items": [{
                "price_data": {
                    "currency": currency, "unit_amount": amount, "product_data": {"name": name},
                    "recurring": {"interval": interval},
                },
                "quantity": 1,
            }],
            # Sandbox pricing is exact. Leave the account's Managed Payments
            # defaults untouched and use standard Checkout for this session.
            "managed_payments": {"enabled": False},
            "allowed_payment_method_types": ["card"],
            "success_url": origin + "/#billing/return",
            "cancel_url": origin + "/#billing/cancel",
        }, options={"idempotency_key": "vms-checkout-" + order})
        return result.to_dict()
    except (stripe.StripeError, OSError):
        raise BillingUnavailable from None


def retrieve_session(session_id: str, *, expand: bool = False) -> dict:
    import stripe

    params = {"expand": ["subscription.latest_invoice.payments"]} if expand else {}
    try:
        return _client().v1.checkout.sessions.retrieve(session_id, params=params).to_dict()
    except (stripe.StripeError, OSError):
        raise BillingUnavailable from None


def checkout_url(session: dict, order: str) -> str:
    try:
        url = session["url"]
        parsed = urlsplit(url)
        if (session["livemode"] is False and session["mode"] == "subscription"
                and session["status"] == "open" and session["client_reference_id"] == order
                and session["id"].startswith("cs_test_") and parsed.scheme == "https"
                and parsed.netloc == "checkout.stripe.com"):
            return url
    except (ValueError, AttributeError, KeyError, TypeError):
        raise BillingUnavailable from None
    raise BillingUnavailable


def verified_event(body: bytes, signature: str) -> dict:
    import stripe

    try:
        stripe.Webhook.construct_event(
            body, signature, settings.STRIPE_WEBHOOK_SECRET, tolerance=SIGNATURE_WINDOW
        )
        timestamp = next(part[2:] for part in signature.split(",") if part.startswith("t="))
        event = json.loads(body)
        if (abs(time.time() - int(timestamp)) > SIGNATURE_WINDOW
                or event["livemode"] is not False or not event["id"].startswith("evt_")
                or not isinstance(event["data"]["object"], dict)):
            raise InvalidPaymentEvent
        return event
    except (stripe.SignatureVerificationError, ValueError, KeyError, TypeError,
            StopIteration, AttributeError):
        raise InvalidPaymentEvent from None


def portal_login() -> str:
    """Reuse a dedicated sandbox configuration without modifying other portal settings."""
    import stripe

    try:
        configs = _client().v1.billing_portal.configurations
        page = configs.list({"active": True, "limit": 100}).to_dict()
        config = next((row for row in page["data"]
                       if row.get("metadata", {}).get("vms") == "local-portal-v1"), None)
        if config is None:
            if page["has_more"]:
                raise BillingUnavailable
            config = configs.create({
                "metadata": {"vms": "local-portal-v1"},
                "login_page": {"enabled": True},
                "features": {
                    "invoice_history": {"enabled": True},
                    "payment_method_update": {"enabled": True},
                    "subscription_cancel": {"enabled": True, "mode": "at_period_end"},
                },
            }, options={"idempotency_key": "vms-local-portal-v1"}).to_dict()
        url = config["login_page"]["url"]
        target = urlsplit(url)
        if (config["livemode"] is False and target.scheme == "https"
                and target.netloc == "billing.stripe.com" and target.path.startswith("/p/login/")):
            return url
    except (stripe.StripeError, OSError, ValueError, TypeError, AttributeError, KeyError):
        raise BillingUnavailable from None
    raise BillingUnavailable


def event_page(*, since: int, after: str | None, limit: int) -> dict:
    """Read authenticated sandbox events, keeping raw payloads in memory only."""
    import stripe

    params = {
        "types": ["checkout.session.completed", "checkout.session.expired", "invoice.paid",
                  "invoice.payment_failed", "invoice.payment_succeeded",
                  "customer.subscription.updated", "customer.subscription.deleted"],
        "limit": limit, "created": {"gte": since},
    }
    if after:
        params["starting_after"] = after
    try:
        return _client().v1.events.list(params).to_dict()
    except (stripe.StripeError, OSError):
        raise BillingUnavailable from None

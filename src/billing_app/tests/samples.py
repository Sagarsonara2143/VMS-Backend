"""Synthetic Stripe payloads shared by payment and isolation tests."""

from time import time

from ..models import StripeCheckout


def paid_session(order: StripeCheckout) -> dict:
    """A settled monthly USD 19.99 Checkout session for one order."""
    now = int(time())
    suffix = order.session_id.removeprefix("cs_test_")
    subscription, customer = f"sub_{suffix}", f"cus_{suffix}"
    return {
        "id": order.session_id, "livemode": False, "mode": "subscription",
        "client_reference_id": str(order.pk), "status": "complete", "customer": customer,
        "subscription": {
            "metadata": {"vms_order": str(order.pk)}, "id": subscription,
            "customer": customer, "status": "active",
            "items": {"has_more": False, "data": [{
                "current_period_start": now - 100, "current_period_end": now + 100,
                "quantity": 1, "price": {"currency": "usd", "unit_amount": 1999,
                "recurring": {"interval": "month", "interval_count": 1}},
            }]},
            "latest_invoice": {
                "customer": customer, "amount_paid": 1999, "amount_due": 1999,
                "currency": "usd", "status": "paid", "payments": {"data": [{
                    "status": "paid", "amount_paid": 1999,
                    "payment": {"type": "payment_intent", "payment_intent": "pi_demo"},
                }]},
            },
        },
    }


def completed_event(order: StripeCheckout, event_id: str) -> dict:
    return {
        "id": event_id, "type": "checkout.session.completed",
        "data": {"object": {"client_reference_id": str(order.pk)}},
    }

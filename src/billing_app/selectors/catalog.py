"""Bounded platform plan queries."""

from django.db.models import Q

from src.tenant_app.services.registration import pending_application

from ..constants import PAGE_SIZE, STRIPE_CURRENCIES
from ..models import Plan, StripeCheckout


def plans(page: int) -> tuple[list[Plan], bool]:
    offset = (page - 1) * PAGE_SIZE
    rows = list(Plan.objects.order_by("-created_at", "id")[offset:offset + PAGE_SIZE + 1])
    return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE


def offers(*, payment_token: str, page: int) -> tuple[list[Plan], bool, str | None]:
    """Resume the existing Stripe reservation, even after a catalog revision."""
    with pending_application(payment_token) as application:
        order = StripeCheckout.objects.select_related("plan").filter(
            application=application, closed=False
        ).first()
        offset = (page - 1) * PAGE_SIZE
        eligible = Q(is_available=True, is_visible=True, trial_days=0, price__gt=0, currency__in=STRIPE_CURRENCIES)
        if order:
            eligible |= Q(pk=order.plan_id)
        rows = list(Plan.objects.filter(eligible).order_by("-featured", "price", "id")[offset:offset + PAGE_SIZE + 1])
        return rows[:PAGE_SIZE], len(rows) > PAGE_SIZE, str(order.plan_id) if order else None

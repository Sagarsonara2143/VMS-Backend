"""Provider-issued recurring Checkout links for a single application."""

import logging
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.utils import timezone

from integrations.payments import stripe_gateway
from src.tenant_app.services.onboarding import billing_application
from src.user_app.models import User

from ..constants import STRIPE_CURRENCIES
from ..enums import Cycle
from ..exception import BillingConflict, BillingUnavailable
from ..models import Plan, StripeCheckout
from ..selectors.plans import valid_plans
from .catalog import require_billing

logger = logging.getLogger(__name__)


def terms(plan: Plan) -> dict:
    amount = int(plan.price * 100)
    if plan.currency not in STRIPE_CURRENCIES or not 0 < amount <= 99999999:
        raise BillingConflict
    return {
        "amount": amount, "currency": plan.currency.lower(),
        "interval": {Cycle.MONTHLY: "month", Cycle.ANNUAL: "year"}[plan.cycle],
    }


def checkout(*, actor: User, application_id: UUID, plan_id: UUID, request_id: str) -> str:
    require_billing(actor)
    if not settings.STRIPE_ENABLED:
        raise BillingUnavailable
    with billing_application(actor=actor, application_id=application_id, lock=True) as application:
        if application.tenant_id and application.tenant.status == "closed":
            raise BillingConflict
        if valid_plans().filter(pk=application_id).exists():
            raise BillingConflict
        plan = Plan.objects.filter(pk=plan_id).first()
        if not plan:
            raise BillingConflict
        pricing = terms(plan)
        order = StripeCheckout.objects.filter(application=application, closed=False).first()
        if order and not order.session_id and order.created_at < timezone.now() - timedelta(hours=24):
            order.closed = True
            order.save(update_fields=["closed"])
            order = None
        if order and (order.plan_id != plan_id or order.subscription_id):
            raise BillingConflict
        if not order:
            order = StripeCheckout.objects.create(application=application, plan=plan, created_by=actor)

    if order.session_id:
        result = stripe_gateway.retrieve_session(order.session_id)
    else:
        result = stripe_gateway.checkout_session(order=str(order.pk), name=plan.name, **pricing)
    url = stripe_gateway.checkout_url(result, str(order.pk))
    with billing_application(actor=actor, application_id=application_id, lock=True):
        require_billing(actor)
        current = StripeCheckout.objects.filter(pk=order.pk, closed=False).first()
        if not current or current.subscription_id or current.session_id not in (None, result["id"]):
            raise BillingConflict
        if not current.session_id:
            current.session_id = result["id"]
            current.save(update_fields=["session_id"])
    logger.info("Checkout issued actor=%s order=%s request_id=%s", actor.pk, order.pk, request_id)
    return url

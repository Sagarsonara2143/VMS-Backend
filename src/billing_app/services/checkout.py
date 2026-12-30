"""Recurring Checkout links for a single application."""

import logging
from datetime import timedelta
from uuid import UUID

from django.conf import settings
from django.db import connections
from django.utils import timezone

from integrations.payments import stripe_gateway
from src.tenant_app.services.onboarding import billing_application
from src.tenant_app.services.registration import pending_application
from src.user_app.models import User

from ..constants import STRIPE_CURRENCIES, STRIPE_DATABASE as DB
from ..enums import Cycle
from ..exception import BillingConflict, BillingUnavailable
from ..models import Plan, StripeCheckout
from ..selectors.plans import valid_plans
from .catalog import require_billing

logger = logging.getLogger(__name__)


def scope_order(order_id: UUID) -> None:
    """Bind the transaction to a server-resolved order, including staff-created reservations."""
    with connections[DB].cursor() as cursor:
        cursor.execute(
            """SELECT row_security_active('billing_app_stripecheckout'),
                      set_config('vms.stripe_order', %s, true)""", [str(order_id)],
        )
        if not cursor.fetchone()[0]:
            raise BillingUnavailable


def terms(plan: Plan) -> dict:
    amount = int(plan.price * 100)
    if plan.currency not in STRIPE_CURRENCIES or not 0 < amount <= 99999999:
        raise BillingConflict
    return {
        "amount": amount, "currency": plan.currency.lower(),
        "interval": {Cycle.MONTHLY: "month", Cycle.ANNUAL: "year"}[plan.cycle],
    }


def checkout(*, actor: User, application_id: UUID, plan_id: UUID, request_id: str) -> str:
    return _issue(actor=actor, application_id=application_id, plan_id=plan_id, request_id=request_id)


def customer_checkout(*, payment_token: str, plan_id: UUID, request_id: str) -> str:
    return _issue(token=payment_token, plan_id=plan_id, request_id=request_id)


def _issue(*, plan_id: UUID, request_id: str, actor: User | None = None,
           application_id: UUID | None = None, token: str = "") -> str:
    def scope():
        if actor is not None and application_id is not None:
            require_billing(actor)
            return billing_application(actor=actor, application_id=application_id, lock=True)
        return pending_application(token)

    with scope() as application:
        if not settings.STRIPE_ENABLED:
            raise BillingUnavailable
        application_id = application.pk
        email = application.admin_email
        owner = actor or application.applicant
        if not application.tenant_id and (
            application.applicant.email != email or application.applicant.is_staff
            or application.applicant.is_superuser or not application.applicant.is_active
        ):
            raise BillingConflict
        if application.tenant_id and application.tenant.status == "closed":
            raise BillingConflict
        if valid_plans().filter(pk=application_id).exists():
            raise BillingConflict
        order = StripeCheckout.objects.filter(application=application, closed=False).first()
        if order and not order.session_id and order.created_at < timezone.now() - timedelta(hours=24):
            if order.created_by_id != owner.pk:
                scope_order(order.pk)
            order.closed = True
            order.save(update_fields=["closed"])
            order = None
        if order and (order.plan_id != plan_id or order.subscription_id):
            raise BillingConflict
        if order:
            plan = order.plan
        else:
            plan = Plan.objects.select_for_update().filter(pk=plan_id, is_available=True, trial_days=0).first()
            if not plan or (actor is None and not plan.is_visible):
                raise BillingConflict
            order = StripeCheckout.objects.create(application=application, plan=plan, created_by=owner)
        pricing = terms(plan)

    if order.session_id:
        result = stripe_gateway.retrieve_session(order.session_id)
    else:
        result = stripe_gateway.checkout_session(order=str(order.pk), name=plan.name, email=email, **pricing)
    url = stripe_gateway.checkout_url(result, str(order.pk))
    with scope() as application:
        current = StripeCheckout.objects.filter(
            pk=order.pk, application=application, plan_id=plan_id, closed=False
        ).first()
        if not current or current.subscription_id or current.session_id not in (None, result["id"]):
            raise BillingConflict
        if not current.session_id:
            if current.created_by_id != owner.pk:
                scope_order(current.pk)
            current.session_id = result["id"]
            current.save(update_fields=["session_id"])
    logger.info("Checkout issued actor=%s order=%s request_id=%s", owner.pk, order.pk, request_id)
    return url

"""Verify settlement from current Stripe state and serialize it with onboarding."""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from django.db import DatabaseError, connections, transaction
from django.utils import timezone

from integrations.payments.stripe_gateway import retrieve_session
from src.tenant_app.exception import ApplicationConflict, IsolationUnavailableError
from src.tenant_app.services.onboarding import lock_payment_application, provision_paid

from ..constants import STRIPE_DATABASE as DB
from ..exception import BillingUnavailable, InvalidPaymentEvent
from ..models import PlanValidation, StripeCheckout, StripeReceipt
from .checkout import terms


@dataclass(frozen=True)
class State:
    subscription: str
    customer: str
    start: datetime
    end: datetime
    paid: bool
    closed: bool
    past_due: bool = False


def order_reference(event: dict) -> UUID | None:
    """Ignore events unrelated to VMS. Metadata is a lookup hint, never evidence."""
    try:
        kind = event["type"]
        obj = event["data"]["object"]
        if kind in ("checkout.session.completed", "checkout.session.expired"):
            key = obj.get("client_reference_id")
        elif kind in ("customer.subscription.updated", "customer.subscription.deleted"):
            key = obj["metadata"].get("vms_order")
        elif kind in ("invoice.paid", "invoice.payment_failed", "invoice.payment_succeeded"):
            details = (obj.get("parent") or {}).get("subscription_details") or {}
            key = (details.get("metadata") or {}).get("vms_order")
        else:
            return None
        return UUID(key) if key else None
    except (ValueError, AttributeError, TypeError, KeyError):
        raise InvalidPaymentEvent from None


def settlement(order: StripeCheckout, session: dict) -> State | None:
    """Accept only a single matching recurring item and its fully paid current invoice."""
    try:
        if (session["id"] != order.session_id or session["livemode"] is not False
                or session["client_reference_id"] != str(order.pk) or session["mode"] != "subscription"):
            raise BillingUnavailable
        if session["status"] == "expired" and not order.subscription_id:
            return None
        if session["status"] != "complete":
            raise BillingUnavailable
        sub = session["subscription"]
        customer = session["customer"]
        if (not customer.startswith("cus_") or sub["customer"] != customer
                or not sub["id"].startswith("sub_") or sub["metadata"]["vms_order"] != str(order.pk)
                or order.subscription_id not in (None, sub["id"])
                or order.customer_id not in (None, customer) or sub["items"]["has_more"]):
            raise BillingUnavailable
        item, = sub["items"]["data"]
        price = item["price"]
        expected = terms(order.plan)
        invoice = sub["latest_invoice"]
        start = datetime.fromtimestamp(item["current_period_start"], UTC)
        end = datetime.fromtimestamp(item["current_period_end"], UTC)
        paid = (
            sub["status"] == "active" and item["quantity"] == 1
            and price["unit_amount"] == expected["amount"]
            and price["currency"] == expected["currency"]
            and price["recurring"]["interval"] == expected["interval"]
            and price["recurring"]["interval_count"] == 1
            and invoice["status"] == "paid" and invoice["customer"] == customer
            and invoice["currency"] == expected["currency"]
            and invoice["amount_paid"] == invoice["amount_due"] == expected["amount"]
            and any(
                entry["status"] == "paid" and entry["amount_paid"] == expected["amount"]
                and entry["payment"]["type"] == "payment_intent"
                and entry["payment"]["payment_intent"].startswith("pi_")
                for entry in invoice["payments"]["data"]
            )
            and start <= timezone.now() < end
        )
        return State(sub["id"], customer, start, end, paid, sub["status"] in ("canceled", "incomplete_expired"),
                     sub["status"] in ("past_due", "unpaid"))
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, OverflowError, OSError):
        raise BillingUnavailable from None


def _scope(order_id: UUID) -> None:
    with connections[DB].cursor() as cursor:
        cursor.execute(
            """SELECT row_security_active('billing_app_stripecheckout'),
                      set_config('vms.stripe_order', %s, true)""", [str(order_id)],
        )
        if not cursor.fetchone()[0]:
            raise BillingUnavailable


def _apply(order: StripeCheckout, state: State | None, tenant_id: UUID | None) -> None:
    if state is None:
        order.closed = True
    else:
        order.subscription_id = state.subscription
        order.customer_id = state.customer
        order.closed = state.closed
        records = PlanValidation.objects.using(DB).filter(application_id=order.application_id)
        reference = "stripe:" + str(order.pk)
        if state.paid:
            order.tenant_id = tenant_id
            PlanValidation.objects.using(DB).update_or_create(
                application_id=order.application_id,
                defaults={"plan_reference": reference, "validated_at": state.start,
                          "paid_through": state.end,
                          "valid_until": state.end + timedelta(days=order.plan.grace_days),
                          "revoked_at": None},
            )
        elif not state.past_due:
            records.filter(plan_reference=reference, revoked_at=None).update(revoked_at=timezone.now())
    order.revision += 1
    order.save(using=DB, update_fields=["revision", "closed", "tenant", "subscription_id", "customer_id"])


def reconcile(event: dict) -> None:
    """Fetch outside locks. Concurrent deliveries retry against a new revision."""
    order_id = order_reference(event)
    if not order_id:
        return
    try:
        orders = StripeCheckout.objects.using(DB)
        receipts = StripeReceipt.objects.using(DB)
        with transaction.atomic(using=DB):
            _scope(order_id)
            if receipts.filter(pk=event["id"]).exists():
                return
            order = orders.select_related("plan").filter(pk=order_id, closed=False).first()
            if not order:
                return
            if not order.session_id:
                raise BillingUnavailable
        snapshot = settlement(order, retrieve_session(order.session_id, expand=True))
        with transaction.atomic(using=DB):
            _scope(order_id)
            tenant_id = lock_payment_application(order.application_id, using=DB)
            current = orders.select_for_update().get(pk=order_id)
            if current.closed or receipts.filter(pk=event["id"]).exists():
                return
            if current.revision != order.revision:
                raise BillingUnavailable
            _apply(current, snapshot, tenant_id)
            if snapshot and snapshot.paid and tenant_id is None:
                provision_paid(current.application_id, order_id)
            receipts.create(event_id=event["id"], kind=event["type"], checkout_id=order_id)
    except (DatabaseError, ApplicationConflict, IsolationUnavailableError) as exc:
        raise BillingUnavailable from exc

"""Platform billing operations."""

import logging
from uuid import UUID

from django.db import DatabaseError, IntegrityError, transaction

from src.user_app.models import User

from ..exception import BillingConflict, BillingDenied, BillingUnavailable
from ..models import Plan
from ..permissions import can_manage_billing
from ..selectors.catalog import plans

logger = logging.getLogger(__name__)


def require_billing(actor: User) -> None:
    try:
        if not can_manage_billing(actor):
            raise BillingDenied
    except DatabaseError as exc:
        raise BillingUnavailable from exc


def list_plans(*, actor: User, page: int) -> tuple[list[Plan], bool]:
    try:
        require_billing(actor)
        return plans(page)
    except DatabaseError as exc:
        raise BillingUnavailable from exc


def create_plan(*, actor: User, fields: dict, request_id: str, replaces: UUID | None = None) -> Plan:
    try:
        with transaction.atomic():
            require_billing(actor)
            if replaces:
                previous = Plan.objects.select_for_update().filter(pk=replaces, is_available=True).first()
                if not previous:
                    raise BillingConflict
                previous.is_available = previous.is_visible = False
                previous.save(update_fields=["is_available", "is_visible"])
            plan = Plan.objects.create(**fields, created_by=actor, request_id=request_id)
    except IntegrityError as exc:
        if getattr(exc.__cause__, "sqlstate", None) == "23505":
            raise BillingConflict from exc
        raise BillingUnavailable from exc
    except DatabaseError as exc:
        raise BillingUnavailable from exc
    logger.info("Plan created actor=%s plan=%s replaces=%s request_id=%s", actor.pk, plan.pk, replaces, request_id)
    return plan


def publish(*, actor: User, plan_id: UUID, fields: dict, request_id: str) -> Plan:
    """Only display settings may change in place."""
    require_billing(actor)
    try:
        with transaction.atomic():
            plan = Plan.objects.select_for_update().filter(pk=plan_id).first()
            if not plan or (fields["is_visible"] and (plan.trial_days or plan.price <= 0)):
                raise BillingConflict
            for key in ("is_visible", "is_available", "featured"):
                setattr(plan, key, fields[key])
            plan.save(update_fields=["is_visible", "is_available", "featured"])
    except DatabaseError as exc:
        raise BillingUnavailable from exc
    logger.info("Catalog publication actor=%s plan=%s request_id=%s", actor.pk, plan_id, request_id)
    return plan

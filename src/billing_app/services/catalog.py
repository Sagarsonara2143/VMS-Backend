"""Platform billing operations."""

import logging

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


def create_plan(*, actor: User, fields: dict, request_id: str) -> Plan:
    try:
        with transaction.atomic():
            require_billing(actor)
            plan = Plan.objects.create(**fields, created_by=actor, request_id=request_id)
    except IntegrityError as exc:
        if getattr(exc.__cause__, "sqlstate", None) == "23505":
            raise BillingConflict from exc
        raise BillingUnavailable from exc
    except DatabaseError as exc:
        raise BillingUnavailable from exc
    logger.info("Plan created actor=%s plan=%s request_id=%s", actor.pk, plan.pk, request_id)
    return plan

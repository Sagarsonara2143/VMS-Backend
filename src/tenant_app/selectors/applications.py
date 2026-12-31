"""Bounded platform and applicant views."""

from uuid import UUID

from django.db import DatabaseError, connection, transaction
from django.db.models import Count, Q
from django.db.models.functions import Lower, Trim

from src.billing_app.selectors.plans import plan_indicator

from ..enums import TenantStatus
from ..exception import IsolationUnavailableError
from ..models import CompanyApplication, Tenant


def applications(
    *, actor_id: UUID, provider: bool, search: str, offset: int, limit: int, status: str = "", sort: str = "recent"
) -> tuple[int, list[CompanyApplication], dict[str, int] | None]:
    order = {
        "recent": "-created_at",
        "oldest": "created_at",
        "name": Lower("name").asc(),
        "name_desc": Lower("name").desc(),
    }
    rows = CompanyApplication.objects.select_related("tenant").order_by(order[sort], "id")
    if provider:
        rows = rows.annotate(plan_valid=plan_indicator())
    else:
        rows = rows.filter(applicant_id=actor_id)
    if search:
        rows = rows.filter(Q(code__istartswith=search) | Q(name__icontains=search))
    conditions = {
        state.value: Q(tenant__isnull=True) | Q(tenant__status=state)
        if state == TenantStatus.PENDING else Q(tenant__status=state)
        for state in TenantStatus
    }
    totals = None
    if provider:
        totals = rows.aggregate(**{
            key: Count("pk", filter=condition) for key, condition in conditions.items()
        })
    if status:
        rows = rows.filter(conditions[status])
    if totals is None:
        count = rows.count()
    else:
        count = totals[status] if status else sum(totals.values())
    return count, list(rows[offset:offset + limit]), totals


def _lookup_scope(code: str) -> None:
    """Fail closed if either policy is missing or the runtime bypasses RLS."""
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT set_config('vms.registration_code', %s, true),
                      row_security_active('tenant_app_companyapplication'),
                      row_security_active('tenant_app_tenant'),
                      (SELECT count(*) = 2 FROM pg_policy
                       WHERE polname = 'registration_code_lookup'
                         AND polrelid IN ('tenant_app_companyapplication'::regclass,
                                          'tenant_app_tenant'::regclass))""",
            [code],
        )
        if not all(cursor.fetchone()):
            raise IsolationUnavailableError


def code_reserved(code: str) -> bool:
    """Disclose only existence, using the normalization from both unique indexes."""
    try:
        with transaction.atomic(durable=True):
            _lookup_scope(code)
            return any(
                model.objects.alias(normalized=Lower(Trim("code"))).filter(normalized=code).exists()
                for model in (CompanyApplication, Tenant)
            )
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc


def pending_receipt(code: str, email: str) -> CompanyApplication | None:
    """Only the stored, matching administrator can receive a replacement link."""
    try:
        with transaction.atomic(durable=True):
            _lookup_scope(code)
            return CompanyApplication.objects.alias(normalized=Lower(Trim("code"))).filter(
                normalized=code, tenant_id=None, admin_email=email,
            ).only("id", "code", "admin_email").first()
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc

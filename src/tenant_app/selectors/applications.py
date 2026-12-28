"""Bounded platform and applicant views."""

from uuid import UUID

from django.db.models import Count, Q

from src.billing_app.selectors.plans import plan_indicator

from ..enums import TenantStatus
from ..models import CompanyApplication


def applications(
    *, actor_id: UUID, provider: bool, search: str, offset: int, limit: int, status: str = ""
) -> tuple[int, list[CompanyApplication], dict[str, int] | None]:
    rows = CompanyApplication.objects.select_related("tenant").order_by("-created_at", "id")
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

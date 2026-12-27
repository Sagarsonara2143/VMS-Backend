"""Bounded platform and applicant views."""

from uuid import UUID

from django.db.models import Q

from src.billing_app.selectors.plans import plan_indicator

from ..models import CompanyApplication


def applications(*, actor_id: UUID, provider: bool, search: str, offset: int, limit: int):
    rows = CompanyApplication.objects.select_related("tenant").order_by("-created_at", "id")
    if provider:
        rows = rows.annotate(plan_valid=plan_indicator())
    else:
        rows = rows.filter(applicant_id=actor_id)
    if search:
        rows = rows.filter(Q(code__istartswith=search) | Q(name__icontains=search))
    return rows.count(), list(rows[offset:offset + limit])

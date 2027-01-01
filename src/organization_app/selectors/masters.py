"""Constrain every query to the authorized company and branch set."""

from django.db.models import Q, QuerySet

from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied
from src.role_app.services.access import Actor
from ..models import Branch, BranchAccess, Designation, Master, VisitPurpose


def scoped(model: type[Master], actor: Actor, grants: set[str]) -> QuerySet:
    rows = model.objects.filter(tenant_id=actor.tenant_id)
    if Permission.ORGANIZATION in grants:
        return rows
    if Permission.BRANCH not in grants:
        raise RoleAccessDenied
    allowed = BranchAccess.objects.filter(
        tenant_id=actor.tenant_id, user_id=actor.user_id, branch__is_active=True
    ).values("branch_id")
    if model in (Designation, VisitPurpose) or model._meta.label_lower == "visitor_app.visitortype":
        return rows.filter(is_active=True) if allowed.exists() else rows.none()
    if model is Branch:
        return rows.filter(pk__in=allowed)
    return rows.filter(branch_id__in=allowed)


def filtered(rows: QuerySet, query: dict) -> QuerySet:
    if query["search"]:
        rows = rows.filter(Q(name__icontains=query["search"]) | Q(code__istartswith=query["search"]))
    if "active" in query:
        rows = rows.filter(is_active=query["active"])
    if ("branch_id" in query and rows.model not in (Designation, VisitPurpose)
            and rows.model._meta.label_lower != "visitor_app.visitortype"):
        field = "pk" if rows.model is Branch else "branch_id"
        rows = rows.filter(**{field: query["branch_id"]})
    return rows.order_by("name", "id")

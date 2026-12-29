"""Master operations run inside the tenant authorization transaction."""

from contextlib import contextmanager
from uuid import UUID

from django.db import IntegrityError, connection

from src.billing_app.selectors.plans import capacity, purchased_plan
from src.gate_app.models import Gate
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.selectors.access import is_company_admin
from src.role_app.services.access import Actor, authorized
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.selectors.tenants import active_member_id
from ..exception import MasterConflict
from ..models import Branch, BranchAccess, Department, Designation, Employee, Master, MasterEvent
from ..selectors.masters import filtered, scoped

PAGE_SIZE = 25


@contextmanager
def master_scope(actor: Actor, *, write: bool = False):
    with authorized(actor, write=write) as grants:
        if not {Permission.ORGANIZATION, Permission.BRANCH} & grants:
            raise RoleAccessDenied
        tables = [model._meta.db_table for model in (
            Branch, BranchAccess, Department, Designation, Employee, Gate, MasterEvent
        )]
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT bool_and(coalesce(row_security_active(to_regclass(t)), false)) "
                "FROM unnest(%s::text[]) AS t", [tables]
            )
            if not cursor.fetchone()[0]:
                raise IsolationUnavailableError
        yield grants


def _get(rows, pk: UUID):
    row = rows.filter(pk=pk).first()
    if not row:
        raise RoleTargetUnavailable
    return row


def read(actor: Actor, model: type[Master], query: dict, pk: UUID | None):
    with master_scope(actor) as grants:
        rows = scoped(model, actor, grants)
        if pk:
            return _get(rows, pk)
        rows = filtered(rows, query)
        start = (query["page"] - 1) * PAGE_SIZE
        return rows.count(), list(rows[start:start + PAGE_SIZE])


def _validate(row: Master, actor: Actor, grants: set[str]) -> None:
    if isinstance(row, (Department, Employee, Gate)):
        _get(scoped(Branch, actor, grants).filter(is_active=True), row.branch_id)
    if isinstance(row, Employee):
        _get(scoped(Department, actor, grants).filter(
            is_active=True, branch_id=row.branch_id
        ), row.department_id)
        _get(scoped(Designation, actor, grants).filter(is_active=True), row.designation_id)
    if row.is_active:
        return
    if isinstance(row, Branch):
        children = (Department, Employee, Gate)
        if any(child.objects.filter(tenant_id=actor.tenant_id, branch=row, is_active=True).exists()
               for child in children):
            raise MasterConflict
    if isinstance(row, (Department, Designation)) and row.employee_set.filter(is_active=True).exists():
        raise MasterConflict


def _audit(actor: Actor, resource: str, target: UUID, operation: str, branch: UUID | None) -> None:
    MasterEvent.objects.create(
        tenant_id=actor.tenant_id, actor_id=actor.user_id, request_id=actor.request_id,
        resource=resource, operation=operation, target_id=target, branch_id=branch,
    )


def save_master(actor: Actor, model: type[Master], data: dict, pk: UUID | None) -> Master:
    with master_scope(actor, write=True) as grants:
        if Permission.ORGANIZATION not in grants and model not in (Employee, Gate):
            raise RoleAccessDenied
        row = _get(scoped(model, actor, grants), pk) if pk else model(tenant_id=actor.tenant_id)
        if pk and isinstance(row, Department) and data.get("branch_id", row.branch_id) != row.branch_id:
            raise MasterConflict
        was_active = pk is not None and row.is_active
        for field, value in data.items():
            setattr(row, field, value)
        _validate(row, actor, grants)
        if row.is_active and not was_active and model in (Branch, Employee, Gate):
            # authorized(write=True) serializes capacity checks and writes per company.
            limit = capacity(actor.tenant_id, model._meta.model_name)
            if limit is None or model.objects.filter(tenant_id=actor.tenant_id, is_active=True).count() >= limit:
                raise MasterConflict
        try:
            row.save()
        except IntegrityError as exc:
            raise MasterConflict from exc
        _audit(actor, model._meta.model_name, row.pk, "update" if pk else "create",
               getattr(row, "branch_id", None))
        return row


def branch_access(actor: Actor, pk: UUID, *, email: str, grant: bool) -> None:
    with master_scope(actor, write=True) as grants:
        if not {Permission.ORGANIZATION, Permission.ASSIGN} <= grants:
            raise RoleAccessDenied
        branch = _get(scoped(Branch, actor, grants), pk)
        if grant and not branch.is_active:
            raise MasterConflict
        target = active_member_id(tenant_id=actor.tenant_id, email=email)
        if not target:
            raise RoleTargetUnavailable
        if target == actor.user_id:
            raise RoleAccessDenied
        match = dict(tenant_id=actor.tenant_id, user_id=target, branch_id=pk)
        if grant:
            _, changed = BranchAccess.objects.get_or_create(**match)
        else:
            changed, _ = BranchAccess.objects.filter(**match).delete()
        if changed:
            _audit(actor, "branch_access", target, "grant" if grant else "revoke", pk)


def dashboard(actor: Actor) -> dict:
    """Count active records without loading employee or location details."""
    with master_scope(actor) as grants:
        admin = Permission.ORGANIZATION in grants and is_company_admin(
            tenant_id=actor.tenant_id, actor_id=actor.user_id,
        )
        resources = {
            "branches": Branch, "departments": Department, "designations": Designation,
            "employees": Employee, "gates": Gate,
        }
        return {
            "tenant_id": actor.tenant_id,
            "is_company_admin": admin,
            "counts": {
                key: scoped(model, actor, grants).filter(is_active=True).count()
                for key, model in resources.items()
            },
            "subscription": purchased_plan(actor.tenant_id) if admin else None,
        }

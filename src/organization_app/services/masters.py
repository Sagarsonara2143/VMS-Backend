"""Master operations run inside the tenant authorization transaction."""

from collections import Counter
from contextlib import contextmanager
from uuid import UUID

from django.db import IntegrityError, connection, transaction
from django.db.models.functions import Lower

from src.billing_app.selectors.plans import capacity, purchased_plan
from src.gate_app.models import Gate
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.selectors.access import is_company_admin
from src.role_app.services.access import Actor, authorized
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.selectors.tenants import active_member_id
from ..exception import MasterConflict, MasterLimitReached, MasterPlanRequired
from ..models import Branch, BranchAccess, Department, Designation, Employee, Master, MasterEvent, VisitPurpose
from ..serializers.employee_import import EmployeeImportRow
from ..selectors.masters import filtered, scoped

PAGE_SIZE = 25


@contextmanager
def master_scope(actor: Actor, *, write: bool = False, resource: type[Master] | None = None):
    with authorized(actor, write=write) as grants:
        if not {Permission.ORGANIZATION, Permission.BRANCH} & grants:
            raise RoleAccessDenied
        tables = [model._meta.db_table for model in (
            Branch, BranchAccess, Department, Designation, Employee, Gate, MasterEvent
        )]
        if resource is VisitPurpose or (resource and resource._meta.label_lower == "visitor_app.visitortype"):
            tables.append(resource._meta.db_table)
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


def read(actor: Actor, model: type[Master], query: dict, pk: UUID | None, *, include_capacity: bool = False):
    with master_scope(actor, resource=model) as grants:
        rows = scoped(model, actor, grants)
        if model in (Department, Employee, Gate):
            rows = rows.select_related("branch")
        if pk:
            return _get(rows, pk)
        rows = filtered(rows, query)
        start = (query["page"] - 1) * PAGE_SIZE
        result = rows.count(), list(rows[start:start + PAGE_SIZE])
        if not include_capacity:
            return result
        record_capacity = None
        if model is Branch and Permission.ORGANIZATION in grants:
            record_capacity = {
                "tenant_id": str(actor.tenant_id),
                "active_count": Branch.objects.filter(tenant_id=actor.tenant_id, is_active=True).count(),
                "limit": capacity(actor.tenant_id, "branch"),
            }
        elif model in (Employee, Gate):
            limit = capacity(actor.tenant_id, model._meta.model_name)
            active_count = model.objects.filter(tenant_id=actor.tenant_id, is_active=True).count()
            record_capacity = {
                "tenant_id": str(actor.tenant_id),
                "status": "plan_required" if limit is None else "limit_reached" if active_count >= limit else "available",
            }
            if Permission.ORGANIZATION in grants:
                record_capacity.update(active_count=active_count, limit=limit)
        return (*result, record_capacity)


def _validate(row: Master, actor: Actor, grants: set[str]) -> None:
    if isinstance(row, (Department, Employee, Gate)):
        row.branch = _get(scoped(Branch, actor, grants).filter(is_active=True), row.branch_id)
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
    with master_scope(actor, write=True, resource=model) as grants:
        return _save_in_scope(actor, grants, model, data, pk)


def _save_in_scope(actor: Actor, grants: set[str], model: type[Master], data: dict, pk: UUID | None) -> Master:
    """Share validation, limits and audit writes inside the caller's write scope."""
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
        limit = capacity(actor.tenant_id, model._meta.model_name)
        if limit is None:
            raise MasterPlanRequired
        if model.objects.filter(tenant_id=actor.tenant_id, is_active=True).count() >= limit:
            raise MasterLimitReached
    try:
        row.save()
    except IntegrityError as exc:
        raise MasterConflict from exc
    _audit(actor, model._meta.model_name, row.pk, "update" if pk else "create",
           getattr(row, "branch_id", None))
    return row


def import_employees(actor: Actor, rows: list[EmployeeImportRow]) -> dict:
    """Create valid rows only, with one tenant lock and a savepoint per row."""
    from ..serializers.masters import EmployeeSerializer

    errors = []
    created = 0
    counts = Counter(row.fields["code"].lower() for row in rows)
    with master_scope(actor, write=True) as grants:
        existing = set(Employee.objects.filter(tenant_id=actor.tenant_id)
                       .annotate(key=Lower("code")).filter(key__in=counts).values_list("key", flat=True))
        related = {}
        for key, model in (("branch", Branch), ("department", Department), ("designation", Designation)):
            codes = {row.fields[key + "_code"].lower() for row in rows}
            related[key] = {
                row.code.lower(): row for row in scoped(model, actor, grants).filter(is_active=True)
                .annotate(key=Lower("code")).filter(key__in=codes)
            }
        for parsed in rows:
            number, row = parsed.number, parsed.fields
            fields = {}
            code = row["code"].lower()
            if counts[code] > 1:
                fields["code"] = ["This code appears more than once in the file."]
            elif code in existing:
                fields["code"] = ["This employee code is already in use."]
            data = {key: value for key, value in row.items() if not key.endswith("_code")}
            data["status"] = data["status"].casefold()
            for key in related:
                target = related[key].get(row[key + "_code"].lower())
                if target is None:
                    fields[key + "_code"] = ["Choose an active record available in your scope."]
                else:
                    data[key + "_id"] = target.pk
            department = related["department"].get(row["department_code"].lower())
            if department and data.get("branch_id") != department.branch_id:
                fields["department_code"] = ["The department must belong to the selected branch."]
            form = EmployeeSerializer(data=data)
            if not form.is_valid():
                fields.update({key: [str(message) for message in messages] for key, messages in form.errors.items()
                               if key not in {"branch_id", "department_id", "designation_id"}})
            if not fields:
                try:
                    with transaction.atomic():
                        _save_in_scope(actor, grants, Employee, form.validated_data, None)
                except RoleTargetUnavailable:
                    fields["non_field_errors"] = ["A related record is no longer available in your scope."]
                except MasterConflict:
                    fields["non_field_errors"] = [
                        "The code conflicts, a reference changed, or the employee plan limit was reached."
                    ]
                else:
                    created += 1
            if fields:
                errors.append({"row": number, "errors": fields})
    return {"total": len(rows), "created": created, "rejected": len(errors), "errors": errors}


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

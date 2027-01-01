"""Gate configuration is administrative; operation requires an explicit current assignment."""

import hashlib
import secrets
from contextlib import contextmanager

from django.core import signing
from django.db import DatabaseError, connection, transaction
from django.db.models import F

from src.billing_app.selectors.plans import valid_plans
from src.organization_app.models import Branch, BranchAccess
from src.organization_app.selectors.masters import scoped
from src.organization_app.services.masters import master_scope
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.selectors.access import permissions_for
from src.role_app.services.access import Actor, authorized
from src.tenant_app.enums import TenantStatus
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.models import CompanyApplication, Tenant
from src.tenant_app.selectors.tenants import active_member_id

from ..constants import GATE_PAGE_SIZE, REGISTRATION_SALT, REGISTRATION_TOKEN_BYTES
from ..exception import GateReferenceUnavailable
from ..models import Gate, GateRegistration, GateSecurityEvent, GuardAssignment


def _require_rls(*models):
    with connection.cursor() as cursor:
        cursor.execute(
            "SELECT bool_and(coalesce(row_security_active(to_regclass(t)), false)) "
            "FROM unnest(%s::text[]) AS t", [[model._meta.db_table for model in models]],
        )
        if not cursor.fetchone()[0]:
            raise IsolationUnavailableError


@contextmanager
def _management(actor: Actor, *, write=False, guards=False):
    with master_scope(actor, write=write) as grants:
        if guards and not {Permission.ORGANIZATION, Permission.ASSIGN} <= grants:
            raise RoleAccessDenied
        _require_rls(GuardAssignment, GateRegistration, GateSecurityEvent)
        yield grants


def _gate(actor, grants, gate_id, *, active=False):
    rows = scoped(Gate, actor, grants)
    if active:
        rows = rows.filter(is_active=True, branch__is_active=True)
    gate = rows.filter(pk=gate_id).first()
    if gate is None:
        raise RoleTargetUnavailable
    return gate


def _record(actor, gate, operation, user_id=None):
    GateSecurityEvent.objects.create(
        tenant_id=actor.tenant_id, gate=gate, actor_id=actor.user_id, target_user_id=user_id,
        operation=operation, request_id=actor.request_id,
    )


def guards(actor: Actor, gate_id, page: int):
    with _management(actor, guards=True) as grants:
        gate = _gate(actor, grants, gate_id)
        rows = GuardAssignment.objects.filter(tenant_id=actor.tenant_id, gate=gate).select_related("user").order_by("id")
        start = (page - 1) * GATE_PAGE_SIZE
        return rows.count(), list(rows[start:start + GATE_PAGE_SIZE])


def change_guard(actor: Actor, gate_id, *, email: str, grant: bool):
    with _management(actor, write=True, guards=True) as grants:
        gate = _gate(actor, grants, gate_id, active=grant)
        target = active_member_id(tenant_id=actor.tenant_id, email=email)
        if target is None:
            raise RoleTargetUnavailable
        if target == actor.user_id:
            raise RoleAccessDenied
        rows = GuardAssignment.objects.filter(tenant_id=actor.tenant_id, gate=gate, user_id=target)
        if not grant:
            changed, _ = rows.delete()
            if changed:
                _record(actor, gate, "guard_removed", target)
            return
        if Permission.GATE not in permissions_for(tenant_id=actor.tenant_id, actor_id=target):
            raise RoleAccessDenied
        if not BranchAccess.objects.filter(tenant_id=actor.tenant_id, user_id=target, branch_id=gate.branch_id,
                                           branch__is_active=True).exists():
            raise RoleAccessDenied
        assignment = rows.first()
        if assignment is None:
            GuardAssignment.objects.create(tenant_id=actor.tenant_id, gate=gate, user_id=target, branch_id=gate.branch_id)
            _record(actor, gate, "guard_assigned", target)
        elif assignment.branch_id != gate.branch_id:
            assignment.branch_id = gate.branch_id
            assignment.save(update_fields=["branch"])
            _record(actor, gate, "guard_assigned", target)


def assigned_gates(actor: Actor, page: int):
    with authorized(actor, Permission.GATE):
        _require_rls(GuardAssignment, Gate, Branch, BranchAccess)
        branches = BranchAccess.objects.filter(
            tenant_id=actor.tenant_id, user_id=actor.user_id, branch__is_active=True,
        ).values("branch_id")
        rows = GuardAssignment.objects.filter(
            tenant_id=actor.tenant_id, user_id=actor.user_id, gate__tenant_id=actor.tenant_id,
            gate__is_active=True, branch_id=F("gate__branch_id"), branch_id__in=branches,
        ).select_related("gate", "branch").order_by("gate__name", "id")
        start = (page - 1) * GATE_PAGE_SIZE
        return rows.count(), list(rows[start:start + GATE_PAGE_SIZE])


def registration_state(actor: Actor, gate_id):
    with _management(actor) as grants:
        gate = _gate(actor, grants, gate_id)
        reference = GateRegistration.objects.filter(tenant_id=actor.tenant_id, gate=gate).first()
        return {"enabled": bool(reference and reference.enabled and reference.branch_id == gate.branch_id
                                and gate.is_active and Branch.objects.filter(
                                    pk=gate.branch_id, tenant_id=actor.tenant_id, is_active=True,
                                ).exists()), "version": reference.version if reference else 0}


def rotate_registration(actor: Actor, gate_id):
    with _management(actor, write=True) as grants:
        gate = _gate(actor, grants, gate_id, active=True)
        reference = GateRegistration.objects.filter(tenant_id=actor.tenant_id, gate=gate).first()
        version = reference.version + 1 if reference else 1
        token = signing.dumps({"r": secrets.token_urlsafe(REGISTRATION_TOKEN_BYTES), "v": version}, salt=REGISTRATION_SALT)
        digest = hashlib.sha256(token.encode()).hexdigest()
        if reference:
            reference.branch_id = gate.branch_id
            reference.token_digest, reference.version, reference.enabled = digest, version, True
            reference.save(update_fields=["branch", "token_digest", "version", "enabled", "updated_at"])
        else:
            GateRegistration.objects.create(tenant_id=actor.tenant_id, gate=gate, branch_id=gate.branch_id,
                                            token_digest=digest, version=version)
        _record(actor, gate, "registration_rotated")
        return {"token": token, "version": version}


def disable_registration(actor: Actor, gate_id):
    with _management(actor, write=True) as grants:
        gate = _gate(actor, grants, gate_id)
        changed = GateRegistration.objects.filter(tenant_id=actor.tenant_id, gate=gate, enabled=True).update(enabled=False)
        if changed:
            _record(actor, gate, "registration_disabled")


@contextmanager
def registration_scope(token: str):
    try:
        payload = signing.loads(token, salt=REGISTRATION_SALT)
    except (signing.BadSignature, ValueError, TypeError) as exc:
        raise GateReferenceUnavailable from exc
    if not isinstance(payload, dict) or not isinstance(payload.get("r"), str) or type(payload.get("v")) is not int:
        raise GateReferenceUnavailable
    digest = hashlib.sha256(token.encode()).hexdigest()
    try:
        with transaction.atomic(durable=True):
            _require_rls(GateRegistration, Gate, Branch, Tenant, CompanyApplication)
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('vms.actor_id', '', true), set_config('vms.tenant_id', '', true), "
                               "set_config('vms.onboarding', '', true), set_config('vms.gate_reference_digest', %s, true)",
                               [digest])
            reference = GateRegistration.objects.filter(token_digest=digest, enabled=True, version=payload["v"]).first()
            if reference is None:
                raise GateReferenceUnavailable
            with connection.cursor() as cursor:
                cursor.execute("SELECT set_config('vms.tenant_id', %s, true)", [str(reference.tenant_id)])
            company = Tenant.objects.filter(pk=reference.tenant_id, status=TenantStatus.ACTIVE).first()
            applications = CompanyApplication.objects.filter(tenant_id=reference.tenant_id).values("id")
            if company is None or not valid_plans().filter(application_id__in=applications).exists():
                raise GateReferenceUnavailable
            gate = Gate.objects.filter(pk=reference.gate_id, tenant_id=reference.tenant_id, is_active=True,
                                       branch_id=reference.branch_id, branch__is_active=True).select_related("branch").first()
            if gate is None:
                raise GateReferenceUnavailable
            gate.company_name = company.name
            yield gate
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc


def resolve_registration(token: str):
    with registration_scope(token) as gate:
        return {"company_name": gate.company_name, "branch_name": gate.branch.name, "gate_name": gate.name}

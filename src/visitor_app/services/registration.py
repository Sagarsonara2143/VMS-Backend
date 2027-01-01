"""Registration creates consent evidence and a visit in one tenant transaction."""

import hashlib
import json
from contextlib import contextmanager

from django.conf import settings
from django.core import signing
from django.db import DatabaseError, IntegrityError, connection, transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from src.billing_app.selectors.plans import valid_plans
from src.gate_app.models import Gate, GuardAssignment
from src.gate_app.services.security import _require_rls, registration_scope
from src.organization_app.models import Branch, BranchAccess, Employee, VisitPurpose
from src.organization_app.services.masters import master_scope
from src.privacy_app.models import PrivacyNotice
from src.role_app.enums import Permission
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.role_app.services.access import authorized
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.models import CompanyApplication, Tenant
from src.user_app.models import User
from ..enums import RegistrationMode, VisitState
from ..constants import RECEIPT_SALT
from ..exception import RegistrationConflict
from ..models import ConsentEvidence, RegistrationEvent, RegistrationPolicy, RegistrationUpload, Visit, VisitorType

def require_tables():
    _require_rls(PrivacyNotice, VisitorType, RegistrationPolicy, Visit, ConsentEvidence, RegistrationEvent,
                 RegistrationUpload, Branch, BranchAccess, Employee, VisitPurpose, Gate, GuardAssignment,
                 Tenant, CompanyApplication)


def audit(tenant_id, actor_id, target_id, operation, request_id):
    RegistrationEvent.objects.create(tenant_id=tenant_id, actor_id=actor_id, target_id=target_id,
                                     operation=operation, request_id=request_id)


def _lock(tenant_id):
    with connection.cursor() as cursor:
        cursor.execute("SELECT pg_advisory_xact_lock(hashtextextended(%s, 0))", [str(tenant_id)])


def configured(query):
    return query.filter(approved=True) if settings.REGISTRATION_REQUIRES_APPROVAL else query


def create_notice(actor, data):
    with master_scope(actor, write=True) as grants:
        if Permission.ORGANIZATION not in grants:
            raise RoleAccessDenied
        require_tables()
        try:
            row = PrivacyNotice.objects.create(tenant_id=actor.tenant_id, created_by=actor.user_id, **data)
        except IntegrityError as exc:
            raise RegistrationConflict from exc
        audit(actor.tenant_id, actor.user_id, row.pk, "notice_created", actor.request_id)
        return row


def create_policy(actor, data):
    with master_scope(actor, write=True) as grants:
        if Permission.ORGANIZATION not in grants:
            raise RoleAccessDenied
        require_tables()
        for model, key in ((Branch, "branch_id"), (VisitorType, "visitor_type_id")):
            if not model.objects.filter(tenant_id=actor.tenant_id, pk=data[key], is_active=True).exists():
                raise RoleTargetUnavailable
        if not PrivacyNotice.objects.filter(tenant_id=actor.tenant_id, pk=data["notice_id"]).exists():
            raise RoleTargetUnavailable
        # OTP requires a verified delivery provider. Enabling it cannot silently bypass verification.
        if data.get("mobile_otp_required"):
            raise ValidationError({"mobile_otp_required": "Mobile verification provider is not configured."})
        try:
            row = RegistrationPolicy.objects.create(tenant_id=actor.tenant_id, created_by=actor.user_id, **data)
        except IntegrityError as exc:
            raise RegistrationConflict from exc
        audit(actor.tenant_id, actor.user_id, row.pk, "policy_created", actor.request_id)
        return row


def current_policy(gate, type_id):
    row = configured(RegistrationPolicy.objects.filter(
        tenant_id=gate.tenant_id, branch_id=gate.branch_id, visitor_type_id=type_id,
        visitor_type__is_active=True,
    )).order_by("-version").first()
    return row if row and row.enabled else None


def list_configuration(actor, model, fields, page):
    with master_scope(actor) as grants:
        if Permission.ORGANIZATION not in grants:
            raise RoleAccessDenied
        require_tables()
        _require_rls(model)
        rows = model.objects.filter(tenant_id=actor.tenant_id).order_by("-version", "id")
        return rows.count(), list(rows.values(*fields)[(page - 1) * 25:page * 25])


def set_enabled(actor, model, pk, enabled):
    with master_scope(actor, write=True) as grants:
        if Permission.ORGANIZATION not in grants:
            raise RoleAccessDenied
        require_tables()
        _require_rls(model)
        row = model.objects.filter(tenant_id=actor.tenant_id, pk=pk).first()
        if row is None:
            raise RoleTargetUnavailable
        if row.enabled != enabled:
            row.enabled = enabled
            row.save(update_fields=["enabled"])
            audit(actor.tenant_id, actor.user_id, row.pk, "configuration_enabled" if enabled else "configuration_disabled",
                  actor.request_id)


def form_for(token):
    with registration_scope(token) as gate:
        require_tables()
        rows = []
        types = list(VisitorType.objects.filter(tenant_id=gate.tenant_id, is_active=True).order_by("name")[:25])
        policies = configured(RegistrationPolicy.objects.filter(
            tenant_id=gate.tenant_id, branch_id=gate.branch_id, visitor_type_id__in=[row.pk for row in types],
        )).select_related("notice").order_by("visitor_type_id", "-version").distinct("visitor_type_id")
        by_type = {policy.visitor_type_id: policy for policy in policies}
        for visitor_type in types:
            policy = by_type.get(visitor_type.pk)
            if policy is None or not policy.enabled:
                continue
            notice = policy.notice
            if settings.REGISTRATION_REQUIRES_APPROVAL and not notice.approved:
                continue
            rows.append({"id": str(visitor_type.pk), "name": visitor_type.name, "policy_id": str(policy.pk),
                         "fields": policy.fields, "host_required": policy.host_required,
                         "induction_required": policy.induction_required, "notice_id": str(notice.pk),
                         "notice_version": notice.version, "notice": notice.translations,
                         "consent_required": notice.consent_required, "upload_limits": policy.upload_limits})
        purposes = list(VisitPurpose.objects.filter(tenant_id=gate.tenant_id, is_active=True)
                        .order_by("name").values("id", "name")[:100])
        return {"visitor_types": rows, "purposes": purposes}


def host_lookup(token, email):
    with registration_scope(token) as gate:
        require_tables()
        host = Employee.objects.filter(tenant_id=gate.tenant_id, branch_id=gate.branch_id,
                                       email__iexact=email, is_active=True, is_host=True, status="active").first()
        if host is None:
            raise RoleTargetUnavailable
        return {"id": str(host.pk), "name": host.name}


def _receipt(tenant_id, request_key):
    return signing.Signer(salt=RECEIPT_SALT).sign_object({"tenant": str(tenant_id), "request": str(request_key)})


def _register(gate, data, mode, actor_id, request_id):
    require_tables()
    _lock(gate.tenant_id)
    digest = hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()
    receipt = _receipt(gate.tenant_id, data["request_key"])
    existing = Visit.objects.filter(tenant_id=gate.tenant_id, request_key=data["request_key"]).first()
    if existing:
        if (existing.request_digest != digest or existing.gate_id != gate.pk or existing.mode != mode
                or existing.assisting_actor != actor_id):
            raise RegistrationConflict
        return {"id": str(existing.pk), "state": existing.state, "receipt": receipt, "created": False}
    policy = RegistrationPolicy.objects.filter(tenant_id=gate.tenant_id, pk=data["policy_id"], branch_id=gate.branch_id).first()
    if policy is None or current_policy(gate, policy.visitor_type_id) != policy:
        raise RegistrationConflict
    notice = configured(PrivacyNotice.objects.filter(tenant_id=gate.tenant_id, pk=policy.notice_id)).first()
    if notice is None or data["language"] not in notice.translations:
        raise RegistrationConflict
    if notice.consent_required and not data["consent"]:
        audit(gate.tenant_id, actor_id, policy.pk, "consent_refused", request_id)
        return {"created": False, "state": "consent_refused"}
    if data["visit_date"] < timezone.localdate():
        raise ValidationError({"visit_date": "Choose today or a future visit date."})
    if not VisitPurpose.objects.filter(pk=data["purpose_id"], tenant_id=gate.tenant_id, is_active=True).exists():
        raise RoleTargetUnavailable
    host_id = data.get("host_id")
    if (policy.host_required and not host_id) or (host_id and not Employee.objects.filter(
        tenant_id=gate.tenant_id, pk=host_id, branch_id=gate.branch_id, is_active=True, is_host=True, status="active",
    ).exists()):
        raise ValidationError({"host_id": "Choose an available host for this branch."})
    errors = {}
    uploads = set(RegistrationUpload.objects.filter(
        tenant_id=gate.tenant_id, gate=gate, policy=policy, request_key=data["request_key"],
    ).values_list("category", flat=True))
    for key, rule in policy.fields.items():
        if rule == "required" and not (key in uploads or data["details"].get(key)):
            errors[key] = "This field is required by the registration configuration."
    for key in data["details"]:
        if key not in policy.fields:
            errors[key] = "This field is not enabled."
    if errors:
        raise ValidationError({"details": errors})
    if policy.mobile_otp_required:
        raise RegistrationConflict
    row = Visit.objects.create(
        tenant_id=gate.tenant_id, branch_id=gate.branch_id, gate=gate, policy=policy,
        visitor_type_id=policy.visitor_type_id, purpose_id=data["purpose_id"], host_id=host_id,
        full_name=data["full_name"], visit_date=data["visit_date"], details=data["details"],
        mode=mode, state=VisitState.INDUCTION if policy.induction_required else VisitState.PENDING,
        request_key=data["request_key"], request_digest=digest,
        receipt_digest=hashlib.sha256(receipt.encode()).hexdigest(), assisting_actor=actor_id,
    )
    ConsentEvidence.objects.create(tenant_id=gate.tenant_id, visit=row, notice=notice, accepted=data["consent"],
                                    language=data["language"], assisting_actor=actor_id)
    audit(gate.tenant_id, actor_id, row.pk, "visit_registered", request_id)
    return {"id": str(row.pk), "state": row.state, "receipt": receipt, "created": True}


def public_register(token, data, request_id):
    with registration_scope(token) as gate:
        return _register(gate, data, RegistrationMode.SELF, None, request_id)


def assisted_register(actor, gate_id, mode, data):
    with authorized(actor, write=True) as grants:
        require_tables()
        gate = Gate.objects.filter(pk=gate_id, tenant_id=actor.tenant_id, is_active=True, branch__is_active=True).first()
        if gate is None:
            raise RoleTargetUnavailable
        if Permission.ORGANIZATION not in grants:
            assigned = Permission.GATE in grants and GuardAssignment.objects.filter(
                tenant_id=actor.tenant_id, gate=gate, user_id=actor.user_id, branch_id=gate.branch_id,
            ).exists() and BranchAccess.objects.filter(
                tenant_id=actor.tenant_id, branch_id=gate.branch_id, user_id=actor.user_id,
            ).exists()
            email = User.objects.get(pk=actor.user_id).email
            own_host = mode == RegistrationMode.PRE_REGISTERED and Employee.objects.filter(
                tenant_id=actor.tenant_id, pk=data.get("host_id"), email__iexact=email,
                branch_id=gate.branch_id, is_host=True, is_active=True, status="active",
            ).exists()
            if not (assigned or own_host):
                raise RoleAccessDenied
        return _register(gate, data, mode, actor.user_id, actor.request_id)


@contextmanager
def _receipt_scope(receipt):
    try:
        signing.Signer(salt=RECEIPT_SALT).unsign_object(receipt)
    except (signing.BadSignature, ValueError, TypeError) as exc:
        raise RoleTargetUnavailable from exc
    with transaction.atomic(durable=True):
        require_tables()
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('vms.actor_id', '', true), set_config('vms.tenant_id', '', true), "
                           "set_config('vms.visit_receipt_digest', %s, true)", [hashlib.sha256(receipt.encode()).hexdigest()])
        visit = Visit.objects.filter(receipt_digest=hashlib.sha256(receipt.encode()).hexdigest()).first()
        if visit is None:
            raise RoleTargetUnavailable
        with connection.cursor() as cursor:
            cursor.execute("SELECT set_config('vms.tenant_id', %s, true)", [str(visit.tenant_id)])
        _lock(visit.tenant_id)
        if not Tenant.objects.filter(pk=visit.tenant_id, status="active").exists():
            raise RoleTargetUnavailable
        applications = CompanyApplication.objects.filter(tenant_id=visit.tenant_id).values("id")
        if not valid_plans().filter(application_id__in=applications).exists():
            raise RoleTargetUnavailable
        if visit.visit_date < timezone.localdate() or not Gate.objects.filter(
            pk=visit.gate_id, tenant_id=visit.tenant_id, branch_id=visit.branch_id,
            is_active=True, branch__is_active=True,
        ).exists():
            raise RoleTargetUnavailable
        yield visit


@contextmanager
def receipt_scope(receipt):
    try:
        with _receipt_scope(receipt) as visit:
            yield visit
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc


@contextmanager
def learner_scope(receipt, actor=None):
    if actor is None:
        with receipt_scope(receipt) as visit:
            yield visit
        return
    with authorized(actor, write=True) as grants:
        require_tables()
        visit = Visit.objects.filter(tenant_id=actor.tenant_id,
                                     receipt_digest=hashlib.sha256(receipt.encode()).hexdigest()).first()
        if visit is None or visit.visit_date < timezone.localdate() or not Gate.objects.filter(
            pk=visit.gate_id, tenant_id=actor.tenant_id, branch_id=visit.branch_id,
            is_active=True, branch__is_active=True,
        ).exists():
            raise RoleTargetUnavailable
        if Permission.ORGANIZATION not in grants:
            if not (Permission.GATE in grants and GuardAssignment.objects.filter(
                tenant_id=actor.tenant_id, gate_id=visit.gate_id, branch_id=visit.branch_id, user_id=actor.user_id,
            ).exists() and BranchAccess.objects.filter(
                tenant_id=actor.tenant_id, branch_id=visit.branch_id, user_id=actor.user_id,
            ).exists()):
                raise RoleAccessDenied
        yield visit

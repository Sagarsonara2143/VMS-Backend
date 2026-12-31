"""Payment-driven provisioning and provider-controlled lifecycle changes."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID, uuid4

from django.conf import settings
from django.db import DatabaseError, IntegrityError, connection, transaction

from src.billing_app.selectors.plans import has_valid_plan
from src.billing_app.services.trials import link_checkout, link_trial
from src.user_app.services.invitations import invite_or_get, reserve_applicant
from src.role_app.services.provisioning import provision_client_admin
from src.user_app.models import User

from ..constants import PAGE_SIZE, PROVIDER_PAGE_SIZE
from ..enums import CompanyAction, TenantStatus
from ..exception import (
    ApplicationConflict,
    CompanyCodeTaken,
    IsolationUnavailableError,
    ProviderAccessDenied,
    TenantAccessDeniedError,
)
from ..models import CompanyApplication, CompanyEvent, Membership, Tenant
from ..permissions import can_manage_companies
from ..selectors.applications import applications
from .context import _scope

logger = logging.getLogger(__name__)


@contextmanager
def _transaction() -> Iterator[None]:
    try:
        with transaction.atomic(durable=True):
            yield
    except IntegrityError as exc:
        constraint = getattr(getattr(exc.__cause__, "diag", None), "constraint_name", None)
        if constraint in {"application_code_unique", "tenant_code_unique"}:
            raise CompanyCodeTaken from exc
        if constraint in {"one_company_per_admin_email", "membership_one_company"}:
            raise ApplicationConflict from exc
        raise IsolationUnavailableError from exc
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc


def _set_scope(actor: User, *, provider: bool) -> None:
    _scope(actor.pk)
    with connection.cursor() as cursor:
        cursor.execute(
            """SELECT row_security_active(to_regclass('tenant_app_companyapplication')),
                      row_security_active(to_regclass('tenant_app_companyevent')),
                      set_config('vms.onboarding', %s, true)""",
            ["provider" if provider else "applicant"],
        )
        if not all(cursor.fetchone()[:2]):
            raise IsolationUnavailableError
        if provider and settings.BILLING_ENABLED:
            cursor.execute(
                """SELECT row_security_active(to_regclass('billing_app_trialsubscription')),
                          EXISTS (SELECT 1 FROM pg_policy
                                  WHERE polrelid = to_regclass('tenant_app_tenant')
                                    AND polname = 'trial_directory' AND NOT polpermissive)"""
            )
            if not all(cursor.fetchone()):
                raise IsolationUnavailableError


@contextmanager
def _onboarding(actor: User, *, manage: bool = False) -> Iterator[bool]:
    """Limit provider visibility to a single transaction after explicit authorization."""
    with _transaction():
        provider = can_manage_companies(actor)
        if manage and not provider:
            raise ProviderAccessDenied
        _set_scope(actor, provider=provider)
        yield provider


def list_applications(
    *, actor: User, request_id: str, page: int = 1, search: str = "", status: str = "", sort: str = "recent"
) -> tuple[bool, int, list[CompanyApplication], dict[str, int] | None]:
    with _onboarding(actor) as provider:
        page_size = PROVIDER_PAGE_SIZE if provider else PAGE_SIZE
        count, rows, totals = applications(
            actor_id=actor.pk, provider=provider, search=search, status=status,
            offset=(page - 1) * page_size, limit=page_size, sort=sort,
        )
        if provider:
            logger.info("Provider application review actor=%s request_id=%s", actor.pk, request_id)
        return provider, count, rows, totals


def submit_verified(*, fields: dict, request_id: str) -> CompanyApplication:
    """Called only after email verification. Never assume a provider session."""
    with _transaction():
        actor = reserve_applicant(fields["admin_email"])
        if not actor or actor.is_staff or actor.is_superuser or actor.has_usable_password():
            raise ApplicationConflict
        _set_scope(actor, provider=False)
        if Membership.objects.filter(user=actor).exists():
            raise ApplicationConflict
        existing = CompanyApplication.objects.filter(applicant=actor, admin_email=actor.email).first()
        if existing:
            if existing.tenant_id or existing.code != fields["code"]:
                raise ApplicationConflict
            return existing
        return _record(actor, fields, request_id)


def _record(actor: User, fields: dict, request_id: str) -> CompanyApplication:
    application = CompanyApplication.objects.create(applicant=actor, **fields)
    CompanyEvent.objects.create(
        application=application, actor_id=actor.pk, request_id=request_id,
        action=CompanyAction.SUBMIT,
    )
    return application


def _activate(application: CompanyApplication, actor: User, request_id: str) -> None:
    if not has_valid_plan(application.pk):
        raise ApplicationConflict
    administrator = invite_or_get(application.admin_email)
    if (not administrator or administrator.is_staff or administrator.is_superuser
            or administrator.pk != application.applicant_id):
        raise ApplicationConflict
    tenant_id = uuid4()
    _scope(actor.pk, tenant_id)
    tenant = Tenant.objects.create(
        id=tenant_id, name=application.name, code=application.code, status=TenantStatus.ACTIVE
    )
    application.tenant = tenant
    application.save(update_fields=["tenant"])
    link_trial(application_id=application.pk, tenant_id=tenant_id)
    link_checkout(application_id=application.pk, tenant_id=tenant_id)
    Membership.objects.create(tenant=tenant, user=administrator)
    provision_client_admin(
        tenant_id=tenant.pk, user_id=administrator.pk, actor_id=actor.pk, request_id=request_id
    )


def provision_paid(application_id: UUID, order_id: UUID) -> None:
    """Called inside reconciliation after locking the application and recording settlement."""
    application = CompanyApplication.objects.select_related("applicant").get(pk=application_id)
    if application.tenant_id:
        return
    actor = application.applicant
    if actor.is_staff or actor.is_superuser or actor.email != application.admin_email:
        raise ApplicationConflict
    _set_scope(actor, provider=True)
    request_id = str(order_id)
    _activate(application, actor, request_id)
    CompanyEvent.objects.create(
        application=application, actor_id=actor.pk, request_id=request_id,
        action=CompanyAction.ACTIVATE, reason="Automatic activation after Stripe settlement",
    )


def decide(
    *, actor: User, application_id: UUID, action: CompanyAction, reason: str, request_id: str
) -> CompanyApplication:
    """Only suspension and paid reactivation are manual operations."""
    with _onboarding(actor, manage=True):
        application = CompanyApplication.objects.select_for_update().filter(pk=application_id).first()
        if not application:
            raise TenantAccessDeniedError
        if not application.tenant_id:
            raise ApplicationConflict
        _scope(actor.pk, application.tenant_id)
        tenant = Tenant.objects.select_for_update().get(pk=application.tenant_id)
        application.tenant = tenant
        transitions = {
            CompanyAction.SUSPEND: (TenantStatus.ACTIVE, TenantStatus.SUSPENDED),
            CompanyAction.REACTIVATE: (TenantStatus.SUSPENDED, TenantStatus.ACTIVE),
        }
        if action not in transitions:
            raise ApplicationConflict
        expected, target = transitions[action]
        if tenant.status == target:
            return application
        if tenant.status != expected:
            raise ApplicationConflict
        if target == TenantStatus.ACTIVE and not has_valid_plan(application.pk):
            raise ApplicationConflict
        tenant.status = target
        tenant.save(update_fields=["status", "updated_at"])
        CompanyEvent.objects.create(
            application=application, actor_id=actor.pk, request_id=request_id,
            action=action, reason=reason,
        )
        return application

@contextmanager
def billing_application(*, actor: User, application_id: UUID, lock: bool) -> Iterator[CompanyApplication]:
    """Authorize a provider and serialize billing changes with activation."""
    with _onboarding(actor, manage=True):
        rows = CompanyApplication.objects.only("id", "tenant_id")
        if lock:
            rows = rows.select_for_update()
        application = rows.filter(pk=application_id).first()
        if not application:
            raise TenantAccessDeniedError
        yield application


def lock_payment_application(application_id: UUID, *, using: str) -> UUID | None:
    """Lock a single application for the verified Stripe order."""
    from django.db import connections

    with connections[using].cursor() as cursor:
        cursor.execute(
            """SELECT row_security_active('tenant_app_companyapplication'),
                      set_config('vms.payment_application', %s, true)""", [str(application_id)],
        )
        if not cursor.fetchone()[0]:
            raise IsolationUnavailableError
    return CompanyApplication.objects.using(using).select_for_update().values_list(
        "tenant_id", flat=True
    ).get(pk=application_id)

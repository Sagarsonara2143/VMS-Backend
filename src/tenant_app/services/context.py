"""Transaction-local PostgreSQL scope for the authenticated actor."""

from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from django.db import DatabaseError, connection, transaction

from ..exception import IsolationUnavailableError, TenantAccessDeniedError
from ..models import Tenant
from ..selectors.tenants import available_tenants


def _scope(actor_id: UUID, tenant_id: UUID | None = None) -> None:
    """Require active RLS on both directory tables, including for owners."""
    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT row_security_active(to_regclass('tenant_app_tenant')),
                   row_security_active(to_regclass('tenant_app_membership')),
                   set_config('vms.actor_id', %s, true),
                   set_config('vms.tenant_id', %s, true)
            """,
            [str(actor_id), str(tenant_id) if tenant_id else ""],
        )
        row = cursor.fetchone()
        if not row or not all(row[:2]):
            raise IsolationUnavailableError


@transaction.atomic(durable=True)
def list_tenants(*, actor_id: UUID, offset: int, limit: int) -> tuple[int, list[Tenant]]:
    """Materialize one bounded page before transaction-local settings expire."""
    try:
        _scope(actor_id)
        tenants = available_tenants(actor_id)
        return tenants.count(), list(tenants[offset:offset + limit])
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc


@contextmanager
def tenant_context(*, actor_id: UUID, tenant_id: UUID) -> Iterator[Tenant]:
    """Authorize a requested UUID before yielding a scoped unit of work."""
    with transaction.atomic(durable=True):
        try:
            _scope(actor_id, tenant_id)
            tenant = available_tenants(actor_id).get(pk=tenant_id)
        except Tenant.DoesNotExist as exc:
            raise TenantAccessDeniedError from exc
        except DatabaseError as exc:
            raise IsolationUnavailableError from exc
        yield tenant


@transaction.atomic(durable=True)
def has_active_membership(*, actor_id: UUID) -> bool:
    """Require a provisioned company before resending administrator invitations."""
    try:
        _scope(actor_id)
        return available_tenants(actor_id).exists()
    except DatabaseError as exc:
        raise IsolationUnavailableError from exc

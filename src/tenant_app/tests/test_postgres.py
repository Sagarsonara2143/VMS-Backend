"""PostgreSQL-only policy tests. Use a dedicated non-bypass test role."""

from uuid import uuid4

from django.db import connection
from django.test import TransactionTestCase

from ..exception import TenantAccessDeniedError
from ..models import Membership, Tenant
from ..rls import DIRECTORY_POLICIES
from ..services.context import list_tenants, tenant_context


class TenantPolicyTests(TransactionTestCase):
    """Shadow the two directory tables with isolated, connection-local fixtures."""

    def test_actor_and_tenant_scope_and_cleanup(self) -> None:
        alice, bob = uuid4(), uuid4()
        first, second, suspended, removed = (uuid4() for _ in range(4))
        with connection.cursor() as cursor:
            cursor.execute("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
            self.assertFalse(cursor.fetchone()[0], "Use an isolated role without BYPASSRLS")
            cursor.execute("CREATE TEMP TABLE tenant_app_tenant (LIKE public.tenant_app_tenant)")
            self.addCleanup(self.drop_fixtures)
            cursor.execute("CREATE TEMP TABLE tenant_app_membership (LIKE public.tenant_app_membership)")
            cursor.executemany(
                """INSERT INTO tenant_app_tenant (id, code, name, status, created_at, updated_at)
                   VALUES (%s, %s, %s, %s, now(), now())""",
                [(first, "A", "First", "active"), (second, "B", "Second", "active"),
                 (suspended, "C", "Third", "suspended"), (removed, "D", "Fourth", "active")],
            )
            cursor.executemany(
                """INSERT INTO tenant_app_membership
                   (id, user_id, tenant_id, is_active, created_at, updated_at)
                   VALUES (%s, %s, %s, %s, now(), now())""",
                [(uuid4(), alice, first, True), (uuid4(), bob, second, True),
                 (uuid4(), alice, suspended, True), (uuid4(), alice, removed, False)],
            )
            cursor.execute(DIRECTORY_POLICIES)

        self.assertFalse(Tenant.objects.exists())
        for actor, expected in ((alice, first), (bob, second)):
            count, rows = list_tenants(actor_id=actor, offset=0, limit=25)
            self.assertEqual(count, 1)
            self.assertEqual([row.pk for row in rows], [expected])
            with tenant_context(actor_id=actor, tenant_id=expected):
                self.assertEqual(Tenant.objects.get().pk, expected)
                self.assertEqual(Membership.objects.get().user_id, actor)
            self.assertFalse(Membership.objects.exists())

        for forbidden in (second, suspended, removed, uuid4()):
            with self.assertRaises(TenantAccessDeniedError):
                with tenant_context(actor_id=alice, tenant_id=forbidden):
                    self.fail("Unexpected access")
            self.assertFalse(Tenant.objects.exists())

    @staticmethod
    def drop_fixtures() -> None:
        """Only drop temporary tables belonging to this connection."""
        with connection.cursor() as cursor:
            cursor.execute("DROP TABLE IF EXISTS pg_temp.tenant_app_membership, pg_temp.tenant_app_tenant")

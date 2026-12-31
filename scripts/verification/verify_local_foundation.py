"""Run synthetic foundation checks using only connection-local temporary tables.

Run with the backend virtual environment from any working directory. This does
not create a test database, migrate, flush tables or copy application records.
Temporary tables exercise services and the directory policy template; they do
not certify deployed foreign keys, every deployed RLS policy or browser flows.
"""

import os
from pathlib import Path
import sys
import unittest


def main() -> int:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.local")

    import django

    django.setup()

    from django.apps import apps
    from django.conf import settings
    from django.core.cache import cache
    from django.core.management import call_command
    from django.db import connection, transaction
    from django.db.migrations.executor import MigrationExecutor
    from django.test import override_settings

    from src.tenant_app.tests.test_postgres import TenantPolicyTests
    from src.user_app.tests.test_session import SessionTests
    from src.organization_app.tests.test_postgres import BranchPolicyTests

    if settings.SETTINGS_MODULE != "config.settings.local" or connection.settings_dict["HOST"] not in {
        "localhost", "127.0.0.1", "::1",
    }:
        raise SystemExit("Use local settings and a direct loopback development database.")

    call_command("check")
    call_command("check_tenant_setup")
    executor = MigrationExecutor(connection)
    executor.loader.check_consistent_history(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        raise SystemExit("Pending migrations remain. Review and apply them separately before verification.")
    with connection.cursor() as cursor:
        for table, policy in (
            ("role_app_role", "role_scope"),
            ("role_app_rolepermission", "grant_scope"),
            ("role_app_assignment", "assignment_scope"),
            ("role_app_roleevent", "event_insert"),
            ("organization_app_branch", "master_scope"),
            ("organization_app_branchaccess", "master_scope"),
            ("organization_app_department", "master_scope"),
            ("organization_app_designation", "master_scope"),
            ("organization_app_employee", "master_scope"),
            ("organization_app_masterevent", "master_scope"),
            ("gate_app_gate", "master_scope"),
        ):
            cursor.execute(
                "SELECT row_security_active(c.oid), EXISTS ("
                "SELECT 1 FROM pg_policy WHERE polrelid = c.oid AND polname = %s) "
                "FROM pg_class c WHERE c.oid = to_regclass(%s)", [policy, table],
            )
            if cursor.fetchone() != (True, True):
                raise SystemExit(f"Check effective RLS and policy {policy} on {table}.")
    print("Migration history and role, organization and gate RLS metadata checks passed.")
    quote = connection.ops.quote_name

    try:
        with connection.cursor() as cursor:
            for model in apps.get_app_config("user_app").get_models():
                table = model._meta.db_table
                cursor.execute(
                    f"CREATE TEMP TABLE {quote(table)} "
                    f"(LIKE public.{quote(table)} INCLUDING ALL)"
                )
                # Identity sequences must be temporary too. Never advance a
                # persistent sequence through a copied serial default.
                for field in model._meta.local_fields:
                    if field.get_internal_type() not in {"AutoField", "BigAutoField", "SmallAutoField"}:
                        continue
                    cursor.execute(
                        "SELECT c.relnamespace = pg_my_temp_schema() FROM pg_class c "
                        "WHERE c.oid = pg_get_serial_sequence(%s, %s)::regclass",
                        [f"pg_temp.{table}", field.column],
                    )
                    row = cursor.fetchone()
                    if not row or not row[0]:
                        raise RuntimeError("A fixture requires a connection-local identity sequence.")

        def session_test(method: str) -> None:
            case = SessionTests(method)
            cache.clear()
            try:
                with transaction.atomic():
                    try:
                        case.setUp()
                        getattr(case, method)()
                        case.tearDown()
                    finally:
                        case.doCleanups()
                        transaction.set_rollback(True)
            finally:
                cache.clear()

        def directory_test() -> None:
            case = TenantPolicyTests("test_actor_and_tenant_scope_and_cleanup")
            try:
                case.test_actor_and_tenant_scope_and_cleanup()
            finally:
                case.doCleanups()

        suite = unittest.TestSuite()
        for method in unittest.defaultTestLoader.getTestCaseNames(SessionTests):
            suite.addTest(unittest.FunctionTestCase(
                lambda method=method: session_test(method), description=method,
            ))
        suite.addTest(unittest.FunctionTestCase(
            directory_test, description="synthetic two-company directory scope and cleanup",
        ))
        def branch_test(method: str) -> None:
            case = BranchPolicyTests(method)
            try:
                case.setUp()
                getattr(case, method)()
            finally:
                case.doCleanups()

        for method in unittest.defaultTestLoader.getTestCaseNames(BranchPolicyTests):
            suite.addTest(unittest.FunctionTestCase(
                lambda method=method: branch_test(method), description=method,
            ))
        with override_settings(
            ALLOWED_HOSTS=["localhost", "127.0.0.1", "testserver"],
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            CACHES={"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}},
            BILLING_ENABLED=False,
            STRIPE_ENABLED=False,
            REQUIRE_STAFF_MFA=False,
        ):
            result = unittest.TextTestRunner(verbosity=2).run(suite)
        return 0 if result.wasSuccessful() else 1
    finally:
        # Closing this connection discards its temporary tables and sequences.
        connection.close()


if __name__ == "__main__":
    raise SystemExit(main())

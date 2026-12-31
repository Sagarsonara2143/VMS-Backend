"""Read-only directory diagnostics. Never print connection details or records."""

from django.core.management.base import BaseCommand, CommandError
from django.db import DatabaseError, connection


class Command(BaseCommand):
    help = "Check directory tables, runtime RLS enforcement and policy presence."

    def handle(self, *args, **options):
        try:
            self.check_database()
        except DatabaseError:
            raise CommandError(
                "Database setup could not be checked. Verify local PostgreSQL is running, "
                "the configured host and port are reachable, and the application role can connect "
                "and inspect the schema. No database changes were made."
            ) from None

    def check_database(self) -> None:
        """Inspect runtime permissions without reading application records."""
        issues = []
        with connection.cursor() as cursor:
            cursor.execute("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
            if cursor.fetchone()[0]:
                issues.append("Runtime role bypasses RLS. Use a restricted application role.")
            for table, policy in (
                ("tenant_app_tenant", "directory_active"),
                ("tenant_app_membership", "directory_self"),
            ):
                cursor.execute(
                    """SELECT row_security_active(oid), has_table_privilege(oid, 'SELECT'),
                              EXISTS (SELECT 1 FROM pg_policy WHERE polrelid = pg_class.oid AND polname = %s)
                       FROM pg_class WHERE oid = to_regclass(%s)""", [policy, table]
                )
                state = cursor.fetchone()
                if not state:
                    issues.append(f"{table} missing. Review pending migrations.")
                elif not all(state):
                    issues.append(f"{table} requires enforced RLS, SELECT and policy {policy}.")
            cursor.execute(
                """SELECT relname FROM pg_class WHERE oid IN (
                       to_regclass('billing_app_trialsubscription'),
                       to_regclass('billing_app_stripecheckout'),
                       to_regclass('billing_app_planvalidation')
                   ) AND NOT has_table_privilege(oid, 'SELECT')"""
            )
            for (table,) in cursor.fetchall():
                issues.append(f"Directory policy requires SELECT on {table}. Check billing grants.")
            cursor.execute(
                """WITH required(rel, col) AS (VALUES
                       ('billing_app_plan', 'featured'),
                       ('billing_app_plan', 'is_visible'),
                       ('billing_app_plan', 'is_available'),
                       ('billing_app_planvalidation', 'paid_through')
                   )
                   SELECT required.rel || '.' || required.col
                   FROM required
                   LEFT JOIN pg_attribute a ON a.attrelid = to_regclass(required.rel)
                     AND a.attname = required.col AND NOT a.attisdropped
                   WHERE a.attnum IS NULL OR NOT has_column_privilege(a.attrelid, a.attnum, 'UPDATE')
                   UNION ALL
                   SELECT 'applicant_order_create policy' WHERE NOT EXISTS (
                       SELECT 1 FROM pg_policy WHERE polrelid = to_regclass('billing_app_stripecheckout')
                         AND polname = 'applicant_order_create'
                   )"""
            )
            for (item,) in cursor.fetchall():
                issues.append(f"Check paid onboarding migrations and UPDATE grants for {item}.")
            cursor.execute(
                """SELECT relname FROM pg_class WHERE oid IN (
                       to_regclass('tenant_app_companyapplication'), to_regclass('tenant_app_tenant')
                   ) AND NOT EXISTS (
                       SELECT 1 FROM pg_policy WHERE polrelid = pg_class.oid
                         AND polname = 'registration_code_lookup'
                   )"""
            )
            for (table,) in cursor.fetchall():
                issues.append(f"{table} needs the registration code lookup policy from tenant_app.0005.")
        if issues:
            raise CommandError("\n".join(issues))
        self.stdout.write("Directory tables, read access and runtime RLS checks passed.")

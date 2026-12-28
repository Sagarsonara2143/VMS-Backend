"""Read-only directory diagnostics. Never print connection details or records."""

from django.core.management.base import BaseCommand, CommandError
from django.db import connection


class Command(BaseCommand):
    help = "Check directory tables, runtime RLS enforcement and policy presence."

    def handle(self, *args, **options):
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
        if issues:
            raise CommandError("\n".join(issues))
        self.stdout.write("Directory tables, read access and runtime RLS checks passed.")

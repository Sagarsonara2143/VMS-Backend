"""PostgreSQL tenant isolation. Review runtime grants separately."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('tenant_app', '0001_initial')]
    operations = [
        migrations.RunSQL(
            sql="""
ALTER TABLE tenant_app_membership ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_membership FORCE ROW LEVEL SECURITY;
CREATE POLICY directory_self ON tenant_app_membership FOR SELECT USING (
    is_active
    AND user_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    AND (
        NULLIF(current_setting('vms.tenant_id', true), '') IS NULL
        OR tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
    )
);

ALTER TABLE tenant_app_tenant ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_tenant FORCE ROW LEVEL SECURITY;
CREATE POLICY directory_active ON tenant_app_tenant FOR SELECT USING (
    status = 'active'
    AND EXISTS (
        SELECT 1 FROM tenant_app_membership AS m
        WHERE m.tenant_id = tenant_app_tenant.id
          AND m.user_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
          AND m.is_active
    )
);
""",
            reverse_sql="""
DROP POLICY directory_active ON tenant_app_tenant;
ALTER TABLE tenant_app_tenant NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_tenant DISABLE ROW LEVEL SECURITY;
DROP POLICY directory_self ON tenant_app_membership;
ALTER TABLE tenant_app_membership NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_membership DISABLE ROW LEVEL SECURITY;
""",
        ),
    ]

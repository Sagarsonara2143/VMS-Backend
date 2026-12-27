"""PostgreSQL tenant isolation. Review runtime grants separately."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('role_app', '0001_initial'), ('tenant_app', '0002_directory_rls')]
    operations = [
        migrations.RunSQL(
            sql="""
ALTER TABLE role_app_assignment ADD CONSTRAINT assignment_tenant_member
  FOREIGN KEY (user_id, tenant_id) REFERENCES tenant_app_membership(user_id, tenant_id);
ALTER TABLE role_app_assignment ADD CONSTRAINT assignment_tenant_role
  FOREIGN KEY (tenant_id, role_id) REFERENCES role_app_role(tenant_id, id);
ALTER TABLE role_app_roleevent ADD CONSTRAINT event_tenant_role
  FOREIGN KEY (tenant_id, role_id) REFERENCES role_app_role(tenant_id, id);

ALTER TABLE role_app_role ENABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_role FORCE ROW LEVEL SECURITY;
CREATE POLICY role_scope ON role_app_role USING
  (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);

ALTER TABLE role_app_rolepermission ENABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_rolepermission FORCE ROW LEVEL SECURITY;
CREATE POLICY grant_scope ON role_app_rolepermission USING
  (EXISTS (SELECT 1 FROM role_app_role r WHERE r.id = role_id));

ALTER TABLE role_app_assignment ENABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_assignment FORCE ROW LEVEL SECURITY;
CREATE POLICY assignment_scope ON role_app_assignment USING
  (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);

ALTER TABLE role_app_roleevent ENABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_roleevent FORCE ROW LEVEL SECURITY;
CREATE POLICY event_insert ON role_app_roleevent FOR INSERT WITH CHECK
  (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
   AND actor_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid);

CREATE POLICY assignment_targets ON tenant_app_membership FOR SELECT USING (
    is_active AND tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
    AND EXISTS (
        SELECT 1 FROM role_app_assignment a
        JOIN role_app_rolepermission g ON g.role_id = a.role_id
        WHERE a.tenant_id = tenant_app_membership.tenant_id
          AND a.user_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
          AND g.code = 'roles.assign'
    )
);
""",
            reverse_sql="""
DROP POLICY assignment_targets ON tenant_app_membership;
ALTER TABLE role_app_roleevent DROP CONSTRAINT event_tenant_role;
ALTER TABLE role_app_assignment DROP CONSTRAINT assignment_tenant_role;
ALTER TABLE role_app_assignment DROP CONSTRAINT assignment_tenant_member;
DROP POLICY event_insert ON role_app_roleevent;
DROP POLICY grant_scope ON role_app_rolepermission;
DROP POLICY assignment_scope ON role_app_assignment;
DROP POLICY role_scope ON role_app_role;
ALTER TABLE role_app_roleevent DISABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_rolepermission DISABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_assignment DISABLE ROW LEVEL SECURITY;
ALTER TABLE role_app_role DISABLE ROW LEVEL SECURITY;
""",
        ),
    ]

"""PostgreSQL tenant isolation. Review runtime grants separately."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [('organization_app', '0001_initial'), ('gate_app', '0001_initial'), ('tenant_app', '0003_onboarding_rls')]
    operations = [
        migrations.RunSQL(
            sql="""
ALTER TABLE organization_app_branch ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_app_branch FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON organization_app_branch USING (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);
ALTER TABLE organization_app_branchaccess ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_app_branchaccess FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON organization_app_branchaccess USING (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);
ALTER TABLE organization_app_department ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_app_department FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON organization_app_department USING (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);
ALTER TABLE organization_app_designation ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_app_designation FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON organization_app_designation USING (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);
ALTER TABLE organization_app_employee ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_app_employee FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON organization_app_employee USING (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);
ALTER TABLE organization_app_masterevent ENABLE ROW LEVEL SECURITY;
ALTER TABLE organization_app_masterevent FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON organization_app_masterevent FOR INSERT WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid AND actor_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid);
ALTER TABLE gate_app_gate ENABLE ROW LEVEL SECURITY;
ALTER TABLE gate_app_gate FORCE ROW LEVEL SECURITY;
CREATE POLICY master_scope ON gate_app_gate USING (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid) WITH CHECK (tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid);
ALTER TABLE organization_app_branchaccess ADD CONSTRAINT organization_app_branchaccess_membership_scope FOREIGN KEY (user_id, tenant_id) REFERENCES tenant_app_membership (user_id, tenant_id);
ALTER TABLE organization_app_branchaccess ADD CONSTRAINT organization_app_branchaccess_branch_scope FOREIGN KEY (tenant_id, branch_id) REFERENCES organization_app_branch (tenant_id, id);
ALTER TABLE organization_app_department ADD CONSTRAINT organization_app_department_branch_scope FOREIGN KEY (tenant_id, branch_id) REFERENCES organization_app_branch (tenant_id, id);
ALTER TABLE organization_app_employee ADD CONSTRAINT organization_app_employee_branch_scope FOREIGN KEY (tenant_id, branch_id) REFERENCES organization_app_branch (tenant_id, id);
ALTER TABLE gate_app_gate ADD CONSTRAINT gate_app_gate_branch_scope FOREIGN KEY (tenant_id, branch_id) REFERENCES organization_app_branch (tenant_id, id);
ALTER TABLE organization_app_employee ADD CONSTRAINT organization_app_employee_department_scope FOREIGN KEY (tenant_id, branch_id, department_id) REFERENCES organization_app_department (tenant_id, branch_id, id);
ALTER TABLE organization_app_employee ADD CONSTRAINT organization_app_employee_designation_scope FOREIGN KEY (tenant_id, designation_id) REFERENCES organization_app_designation (tenant_id, id);
""",
            reverse_sql="""
ALTER TABLE organization_app_employee DROP CONSTRAINT organization_app_employee_designation_scope;
ALTER TABLE organization_app_employee DROP CONSTRAINT organization_app_employee_department_scope;
ALTER TABLE gate_app_gate DROP CONSTRAINT gate_app_gate_branch_scope;
ALTER TABLE organization_app_employee DROP CONSTRAINT organization_app_employee_branch_scope;
ALTER TABLE organization_app_department DROP CONSTRAINT organization_app_department_branch_scope;
ALTER TABLE organization_app_branchaccess DROP CONSTRAINT organization_app_branchaccess_branch_scope;
ALTER TABLE organization_app_branchaccess DROP CONSTRAINT organization_app_branchaccess_membership_scope;
DROP POLICY master_scope ON organization_app_branch;
ALTER TABLE organization_app_branch NO FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_app_branch DISABLE ROW LEVEL SECURITY;
DROP POLICY master_scope ON organization_app_branchaccess;
ALTER TABLE organization_app_branchaccess NO FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_app_branchaccess DISABLE ROW LEVEL SECURITY;
DROP POLICY master_scope ON organization_app_department;
ALTER TABLE organization_app_department NO FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_app_department DISABLE ROW LEVEL SECURITY;
DROP POLICY master_scope ON organization_app_designation;
ALTER TABLE organization_app_designation NO FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_app_designation DISABLE ROW LEVEL SECURITY;
DROP POLICY master_scope ON organization_app_employee;
ALTER TABLE organization_app_employee NO FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_app_employee DISABLE ROW LEVEL SECURITY;
DROP POLICY master_scope ON organization_app_masterevent;
ALTER TABLE organization_app_masterevent NO FORCE ROW LEVEL SECURITY;
ALTER TABLE organization_app_masterevent DISABLE ROW LEVEL SECURITY;
DROP POLICY master_scope ON gate_app_gate;
ALTER TABLE gate_app_gate NO FORCE ROW LEVEL SECURITY;
ALTER TABLE gate_app_gate DISABLE ROW LEVEL SECURITY;
""",
        ),
    ]

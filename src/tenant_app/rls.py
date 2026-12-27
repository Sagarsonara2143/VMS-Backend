"""PostgreSQL policy definitions for a future reviewed schema migration.

These strings are never executed by application startup or request handlers.
Keep a frozen copy in the migration when schema changes are authorized.
"""

DIRECTORY_POLICIES = """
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
"""

REMOVE_DIRECTORY_POLICIES = """
DROP POLICY directory_active ON tenant_app_tenant;
ALTER TABLE tenant_app_tenant NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_tenant DISABLE ROW LEVEL SECURITY;
DROP POLICY directory_self ON tenant_app_membership;
ALTER TABLE tenant_app_membership NO FORCE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_membership DISABLE ROW LEVEL SECURITY;
"""

# Freeze after the directory and role policies, once migrations are authorized.
ONBOARDING_POLICIES = """
ALTER TABLE tenant_app_companyapplication ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_companyapplication FORCE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_companyevent ENABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_companyevent FORCE ROW LEVEL SECURITY;

CREATE POLICY applicant_read ON tenant_app_companyapplication FOR SELECT USING (
  applicant_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
  OR current_setting('vms.onboarding', true) = 'provider'
);
CREATE POLICY applicant_submit ON tenant_app_companyapplication FOR INSERT WITH CHECK (
  applicant_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid AND tenant_id IS NULL
);
CREATE POLICY provider_link ON tenant_app_companyapplication FOR UPDATE USING (
  current_setting('vms.onboarding', true) = 'provider'
) WITH CHECK (
  current_setting('vms.onboarding', true) = 'provider'
  AND tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
);
CREATE POLICY applicant_status ON tenant_app_tenant FOR SELECT USING (
  current_setting('vms.onboarding', true) IN ('applicant', 'provider')
  AND EXISTS (SELECT 1 FROM tenant_app_companyapplication c WHERE c.tenant_id = tenant_app_tenant.id)
);
CREATE POLICY provider_tenant ON tenant_app_tenant FOR ALL USING (
  current_setting('vms.onboarding', true) = 'provider'
  AND id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
) WITH CHECK (
  current_setting('vms.onboarding', true) = 'provider'
  AND id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
);
CREATE POLICY provider_membership ON tenant_app_membership FOR INSERT WITH CHECK (
  current_setting('vms.onboarding', true) = 'provider'
  AND tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
);
CREATE POLICY lifecycle_append ON tenant_app_companyevent FOR INSERT WITH CHECK (
  actor_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
  AND (action = 'submit' OR current_setting('vms.onboarding', true) = 'provider')
);
"""

REMOVE_ONBOARDING_POLICIES = """
DROP POLICY lifecycle_append ON tenant_app_companyevent;
DROP POLICY provider_membership ON tenant_app_membership;
DROP POLICY provider_tenant ON tenant_app_tenant;
DROP POLICY applicant_status ON tenant_app_tenant;
DROP POLICY provider_link ON tenant_app_companyapplication;
DROP POLICY applicant_submit ON tenant_app_companyapplication;
DROP POLICY applicant_read ON tenant_app_companyapplication;
ALTER TABLE tenant_app_companyevent DISABLE ROW LEVEL SECURITY;
ALTER TABLE tenant_app_companyapplication DISABLE ROW LEVEL SECURITY;
"""

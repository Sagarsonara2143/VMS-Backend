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

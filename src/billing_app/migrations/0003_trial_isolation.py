"""Enforce visibility, immutable trial dates and directory expiry in PostgreSQL."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("billing_app", "0002_catalog_trials")]

    operations = [
        migrations.RunSQL(
            sql="""
ALTER TABLE billing_app_trialsubscription ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing_app_trialsubscription FORCE ROW LEVEL SECURITY;

CREATE POLICY trial_read ON billing_app_trialsubscription FOR SELECT USING (
    current_setting('vms.onboarding', true) = 'provider'
    OR EXISTS (
        SELECT 1 FROM tenant_app_membership m
        WHERE m.tenant_id = billing_app_trialsubscription.tenant_id
          AND m.is_active AND m.user_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    )
);
CREATE POLICY trial_start ON billing_app_trialsubscription FOR INSERT WITH CHECK (
    current_setting('vms.onboarding', true) = 'provider'
    AND created_by_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    AND tenant_id IS NULL
    AND EXISTS (
        SELECT 1 FROM billing_app_plan p
        WHERE p.id = plan_id AND p.trial_days > 0
          AND ends_at - starts_at = p.trial_days * interval '24 hours'
    )
    AND EXISTS (
        SELECT 1 FROM tenant_app_companyapplication a
        WHERE a.id = application_id AND a.tenant_id IS NULL
    )
    AND NOT EXISTS (
        SELECT 1 FROM billing_app_planvalidation b
        WHERE b.application_id = billing_app_trialsubscription.application_id
    )
);
CREATE POLICY trial_link ON billing_app_trialsubscription FOR UPDATE USING (
    current_setting('vms.onboarding', true) = 'provider' AND tenant_id IS NULL
) WITH CHECK (
    tenant_id = NULLIF(current_setting('vms.tenant_id', true), '')::uuid
    AND EXISTS (
        SELECT 1 FROM tenant_app_companyapplication a
        WHERE a.id = application_id AND a.tenant_id = billing_app_trialsubscription.tenant_id
    )
);

-- Scope the directory even when the trial UI is disabled after provisioning.
CREATE POLICY trial_directory ON tenant_app_tenant AS RESTRICTIVE FOR SELECT USING (
    current_setting('vms.onboarding', true) = 'provider'
    OR NOT EXISTS (
        SELECT 1 FROM billing_app_trialsubscription s
        LEFT JOIN billing_app_planvalidation b ON b.application_id = s.application_id
        WHERE s.tenant_id = tenant_app_tenant.id AND NOT (
            CASE WHEN b.application_id IS NULL THEN
                s.starts_at <= statement_timestamp() AND statement_timestamp() < s.ends_at
            ELSE
                b.revoked_at IS NULL AND b.validated_at <= statement_timestamp()
                AND statement_timestamp() < b.valid_until AND b.plan_reference <> ''
            END
        )
    )
);
""",
            reverse_sql="""
DROP POLICY trial_directory ON tenant_app_tenant;
DROP POLICY trial_link ON billing_app_trialsubscription;
DROP POLICY trial_start ON billing_app_trialsubscription;
DROP POLICY trial_read ON billing_app_trialsubscription;
ALTER TABLE billing_app_trialsubscription NO FORCE ROW LEVEL SECURITY;
ALTER TABLE billing_app_trialsubscription DISABLE ROW LEVEL SECURITY;
""",
        )
    ]

"""Limit the evidence writer to a single order and apply paid directory expiry."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("billing_app", "0004_stripe_checkout")]
    operations = [
        migrations.RunSQL(
            sql="""
ALTER TABLE billing_app_stripecheckout ENABLE ROW LEVEL SECURITY;
ALTER TABLE billing_app_stripecheckout FORCE ROW LEVEL SECURITY;
CREATE POLICY checkout_read ON billing_app_stripecheckout FOR SELECT USING (
    current_setting('vms.onboarding', true) = 'provider'
    OR id = NULLIF(current_setting('vms.stripe_order', true), '')::uuid
    OR EXISTS (
        SELECT 1 FROM tenant_app_membership m
        WHERE m.tenant_id = billing_app_stripecheckout.tenant_id AND m.is_active
          AND m.user_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    )
);
CREATE POLICY checkout_start ON billing_app_stripecheckout FOR INSERT WITH CHECK (
    current_setting('vms.onboarding', true) = 'provider'
    AND created_by_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    AND tenant_id IS NULL AND session_id IS NULL AND subscription_id IS NULL
    AND customer_id IS NULL AND NOT closed AND revision = 0
);
CREATE POLICY checkout_change ON billing_app_stripecheckout FOR UPDATE USING (
    current_setting('vms.onboarding', true) = 'provider'
    OR id = NULLIF(current_setting('vms.stripe_order', true), '')::uuid
) WITH CHECK (
    tenant_id IS NULL OR EXISTS (
        SELECT 1 FROM tenant_app_companyapplication a
        WHERE a.id = billing_app_stripecheckout.application_id
          AND a.tenant_id = billing_app_stripecheckout.tenant_id
    )
);
CREATE POLICY payment_read ON tenant_app_companyapplication FOR SELECT USING (
    has_table_privilege('billing_app_planvalidation', 'INSERT')
    AND id = NULLIF(current_setting('vms.payment_application', true), '')::uuid
);
CREATE POLICY payment_lock ON tenant_app_companyapplication FOR UPDATE USING (
    has_table_privilege('billing_app_planvalidation', 'INSERT')
    AND id = NULLIF(current_setting('vms.payment_application', true), '')::uuid
) WITH CHECK (false);
CREATE POLICY paid_directory ON tenant_app_tenant AS RESTRICTIVE FOR SELECT USING (
    current_setting('vms.onboarding', true) = 'provider'
    OR NOT EXISTS (
        SELECT 1 FROM billing_app_stripecheckout s
        WHERE s.tenant_id = tenant_app_tenant.id AND NOT EXISTS (
            SELECT 1 FROM billing_app_planvalidation b WHERE b.application_id = s.application_id
              AND b.revoked_at IS NULL AND b.validated_at <= statement_timestamp()
              AND statement_timestamp() < b.valid_until AND b.plan_reference <> ''
        )
    )
);
""",
            reverse_sql="""
DROP POLICY paid_directory ON tenant_app_tenant;
DROP POLICY payment_lock ON tenant_app_companyapplication;
DROP POLICY payment_read ON tenant_app_companyapplication;
DROP POLICY checkout_change ON billing_app_stripecheckout;
DROP POLICY checkout_start ON billing_app_stripecheckout;
DROP POLICY checkout_read ON billing_app_stripecheckout;
ALTER TABLE billing_app_stripecheckout NO FORCE ROW LEVEL SECURITY;
ALTER TABLE billing_app_stripecheckout DISABLE ROW LEVEL SECURITY;
""",
        ),
    ]

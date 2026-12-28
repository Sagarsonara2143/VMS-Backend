"""A verified applicant may only resume the bound pending order."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [
        ("tenant_app", "0004_paid_onboarding"),
        ("billing_app", "0006_paid_onboarding"),
    ]

    operations = [
        migrations.RunSQL(
            sql="""
CREATE POLICY paid_only ON billing_app_trialsubscription AS RESTRICTIVE
    FOR INSERT WITH CHECK (false);

CREATE POLICY applicant_order_read ON billing_app_stripecheckout FOR SELECT USING (
    application_id = NULLIF(current_setting('vms.payment_application', true), '')::uuid
    AND current_setting('vms.onboarding', true) = 'applicant'
    AND EXISTS (
        SELECT 1 FROM tenant_app_companyapplication a
        WHERE a.id = billing_app_stripecheckout.application_id AND a.tenant_id IS NULL
          AND a.applicant_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    )
);
CREATE POLICY applicant_order_create ON billing_app_stripecheckout FOR INSERT WITH CHECK (
    application_id = NULLIF(current_setting('vms.payment_application', true), '')::uuid
    AND current_setting('vms.onboarding', true) = 'applicant'
    AND created_by_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    AND tenant_id IS NULL AND session_id IS NULL AND subscription_id IS NULL
    AND customer_id IS NULL AND NOT closed AND revision = 0
    AND EXISTS (
        SELECT 1 FROM tenant_app_companyapplication a
        WHERE a.id = billing_app_stripecheckout.application_id AND a.tenant_id IS NULL
          AND a.applicant_id = billing_app_stripecheckout.created_by_id
    )
    AND EXISTS (
        SELECT 1 FROM billing_app_plan p WHERE p.id = billing_app_stripecheckout.plan_id
          AND p.is_available AND p.is_visible AND p.price > 0 AND p.trial_days = 0
    )
);
CREATE POLICY applicant_order_session ON billing_app_stripecheckout FOR UPDATE USING (
    application_id = NULLIF(current_setting('vms.payment_application', true), '')::uuid
    AND current_setting('vms.onboarding', true) = 'applicant'
    AND created_by_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    AND session_id IS NULL AND subscription_id IS NULL AND NOT closed
) WITH CHECK (
    application_id = NULLIF(current_setting('vms.payment_application', true), '')::uuid
    AND created_by_id = NULLIF(current_setting('vms.actor_id', true), '')::uuid
    AND tenant_id IS NULL AND subscription_id IS NULL AND customer_id IS NULL
);
""",
            reverse_sql="""
DROP POLICY applicant_order_session ON billing_app_stripecheckout;
DROP POLICY applicant_order_create ON billing_app_stripecheckout;
DROP POLICY applicant_order_read ON billing_app_stripecheckout;
DROP POLICY paid_only ON billing_app_trialsubscription;
""",
        ),
    ]

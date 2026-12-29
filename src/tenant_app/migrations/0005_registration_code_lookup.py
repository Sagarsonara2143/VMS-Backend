"""Permit exact normalized registration code lookups under transaction-local scope."""

from django.db import migrations


class Migration(migrations.Migration):
    dependencies = [("tenant_app", "0004_paid_onboarding")]
    operations = [
        migrations.RunSQL(
            sql="""
CREATE POLICY registration_code_lookup ON tenant_app_companyapplication FOR SELECT USING (
    lower(trim(code)) = nullif(current_setting('vms.registration_code', true), '')
);
CREATE POLICY registration_code_lookup ON tenant_app_tenant FOR SELECT USING (
    lower(trim(code)) = nullif(current_setting('vms.registration_code', true), '')
);
""",
            reverse_sql="""
DROP POLICY registration_code_lookup ON tenant_app_tenant;
DROP POLICY registration_code_lookup ON tenant_app_companyapplication;
""",
        ),
    ]

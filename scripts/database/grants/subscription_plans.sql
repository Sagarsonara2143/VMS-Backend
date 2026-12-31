-- Local development only. Run as the schema owner after billing_app 0007.
BEGIN;
GRANT SELECT, INSERT ON billing_app_plan TO :"runtime_role";
GRANT UPDATE (is_visible, is_available, featured) ON billing_app_plan TO :"runtime_role";
GRANT SELECT ON billing_app_trialsubscription TO :"runtime_role";
GRANT UPDATE (tenant_id) ON billing_app_trialsubscription TO :"runtime_role";
GRANT UPDATE (paid_through) ON billing_app_planvalidation TO :"runtime_role";
COMMIT;

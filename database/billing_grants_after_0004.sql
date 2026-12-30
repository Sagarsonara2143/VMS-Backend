-- Local development only. Run as the schema owner after billing_app 0004.
BEGIN;
GRANT SELECT, INSERT ON billing_app_stripecheckout TO vms_runtime;
GRANT UPDATE (session_id, closed, tenant_id, revision, customer_id, subscription_id)
  ON billing_app_stripecheckout TO vms_runtime;
GRANT SELECT, INSERT ON billing_app_stripereceipt TO vms_runtime;
GRANT INSERT, UPDATE (plan_reference, validated_at, valid_until, revoked_at)
  ON billing_app_planvalidation TO vms_runtime;
COMMIT;

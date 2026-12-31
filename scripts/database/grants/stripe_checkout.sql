-- Local development only. Run as the schema owner after billing_app 0004.
BEGIN;
GRANT SELECT, INSERT ON billing_app_stripecheckout TO :"runtime_role";
GRANT UPDATE (session_id, closed, tenant_id, revision, customer_id, subscription_id)
  ON billing_app_stripecheckout TO :"runtime_role";
GRANT SELECT, INSERT ON billing_app_stripereceipt TO :"runtime_role";
GRANT INSERT, UPDATE (plan_reference, validated_at, valid_until, revoked_at)
  ON billing_app_planvalidation TO :"runtime_role";
COMMIT;

-- Run as schema owner only after the reviewed Phase 1 migrations.
-- This file does not grant application schema ownership or bypass RLS.
BEGIN;
GRANT SELECT, INSERT, UPDATE ON organization_app_visitpurpose TO :"runtime_role";
GRANT SELECT, INSERT, DELETE ON gate_app_guardassignment TO :"runtime_role";
GRANT UPDATE (branch_id) ON gate_app_guardassignment TO :"runtime_role";
GRANT SELECT, INSERT ON gate_app_gateregistration TO :"runtime_role";
GRANT UPDATE (branch_id, token_digest, version, enabled, updated_at) ON gate_app_gateregistration TO :"runtime_role";
GRANT INSERT ON gate_app_gatesecurityevent TO :"runtime_role";
COMMIT;

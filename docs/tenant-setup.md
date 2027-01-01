# Diagnosing a company directory 503

**Current local evidence:** [Foundation verification](foundation-verification.md)
confirmed all recorded migrations applied, no planned operations and effective
runtime directory RLS. The instructions below remain the procedure for a new or
unverified environment; they are not an instruction to reapply migrations.
Connection or database inspection failures now produce a concise `CommandError`
with PostgreSQL reachability and runtime-role guidance, without connection details.


When testing paid onboarding, verify all four [billing column grants](contracts/billing.md#database-rollout) and resume a staff-created reservation as its applicant. Keep row security enforced throughout checkout and reconciliation.

For the billing schema, review [billing deployment and runtime privileges](contracts/billing.md) before migration. Paid onboarding requires the additional role grants for plan publication and paid_through. The trial directory policy requires additional SELECT access even when Stripe is disabled. The [Stripe policy](contracts/stripe.md) introduces a similar dependency. Check both with `python manage.py check_tenant_setup` after deployment.

Review tenant_app.0005_registration_code_lookup before deploying the [company code check](contracts/onboarding.md). Its two policies must be present for registration and receipt recovery.

A successful login and a successful readiness probe do not verify tenant tables or row-level security. The directory checks both tables under the actual database login. Missing schema, missing access or an RLS bypass fails closed with HTTP 503. A healthy account without memberships receives HTTP 200 and an empty results list.

## Review before changing anything

Use the backend virtual environment. These checks do not apply migrations.

```bash
python manage.py check
python manage.py showmigrations
python manage.py migrate --plan
python manage.py check_tenant_setup
```

Run the last check under the **application** database role. It checks directory table presence, SELECT privileges, policy names and effective RLS. It does not certify all policies or test isolation. The [isolation tests](testing/README.md#tenant-isolation-tests) do that.

## Set up a database

**Local status:** the development database was migrated and granted on 2026-12-31, and `check_tenant_setup` passes. Follow these steps for a new database, and again when a migration adds tables or grants.

Two logins are needed. Never use one for both.

| Login | Used for |
|---|---|
| Schema owner, for example `postgres` locally | `migrate` and grants only |
| Restricted application role | `runserver` and `check_tenant_setup`. The only one stored in `.env` |

`permission denied for table django_migrations` from any other command means the grants below are missing.

`permission denied for schema public` during `migrate` means the application role was used. Do not grant it CREATE or ownership. Switch to the owner for one PowerShell session instead:

```powershell
$s = Read-Host "Owner password" -AsSecureString
$env:POSTGRES_USER = "postgres"
$env:POSTGRES_PASSWORD = (New-Object PSCredential 'x',$s).GetNetworkCredential().Password
python manage.py migrate --plan
python manage.py migrate
Remove-Item Env:POSTGRES_USER, Env:POSTGRES_PASSWORD
```

1. Review the initial migrations and the policy migrations. The directory policies are in tenant_app 0002, the role policies in role_app 0002, the onboarding policies in tenant_app 0003 and the organization and gate policies in organization_app 0002. Review dependencies, reverse SQL and grants together.
2. After approval, apply the reviewed graph as the schema owner, as shown above. Do not fake migrations. Keep application traffic stopped during schema and grant changes. Never grant the application schema ownership.
3. After approval, create a dedicated restricted login for the application. The example is for a dedicated local database with the default public schema. Replace `vms_runtime` with your application role, and skip `CREATE ROLE` if it exists. Verify actual schema names and existing privileges first. Use a secure interactive password prompt or secret manager. Do not put passwords in SQL, shell history or documentation.

```sql
CREATE ROLE vms_runtime LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
GRANT USAGE ON SCHEMA public TO vms_runtime;
GRANT SELECT ON django_migrations, django_content_type, auth_permission,
  user_app_user_user_permissions, billing_app_planvalidation TO vms_runtime;
GRANT SELECT, INSERT ON user_app_user TO vms_runtime;
GRANT UPDATE (password, last_login) ON user_app_user TO vms_runtime;
GRANT SELECT, INSERT, UPDATE ON user_app_loginsession, user_app_authenticator,
  user_app_accountinvitation TO vms_runtime;
GRANT SELECT, INSERT, DELETE ON user_app_recoverycode TO vms_runtime;
GRANT SELECT, INSERT ON tenant_app_tenant, tenant_app_membership,
  tenant_app_companyapplication, role_app_role, role_app_rolepermission TO vms_runtime;
GRANT UPDATE (tenant_id) ON tenant_app_companyapplication TO vms_runtime;
GRANT UPDATE (status, updated_at) ON tenant_app_tenant TO vms_runtime;
GRANT SELECT, INSERT, DELETE ON role_app_assignment, organization_app_branchaccess TO vms_runtime;
GRANT SELECT, INSERT, UPDATE ON organization_app_branch, organization_app_department,
  organization_app_designation, organization_app_employee, gate_app_gate TO vms_runtime;
GRANT INSERT ON tenant_app_companyevent, role_app_roleevent, organization_app_masterevent TO vms_runtime;
GRANT USAGE ON SEQUENCE user_app_authenticator_id_seq, user_app_recoverycode_id_seq,
  role_app_assignment_id_seq, role_app_rolepermission_id_seq,
  organization_app_branchaccess_id_seq TO vms_runtime;
```

In psql, use `\password vms_runtime` to set the password privately. Ensure CONNECT is available on the intended development database only. Check inherited PUBLIC privileges including schema CREATE. Use the restricted POSTGRES_USER and POSTGRES_PASSWORD for the running application, keep migration credentials separate and restart Django. A role with SUPERUSER or BYPASSRLS fails the check even with FORCE ROW LEVEL SECURITY.

Also apply the [checkout](../scripts/database/grants/stripe_checkout.sql) and [plan](../scripts/database/grants/subscription_plans.sql) grants, or the check fails.

4. Run `python manage.py check_tenant_setup` again. Confirm both an empty membership list and two-company isolation using synthetic accounts. Verify denied direct requests, cross-tenant foreign keys, transaction cleanup and PostgreSQL role privileges. Test the billing-gated onboarding service separately. A Django superuser is an application identity and must not require a PostgreSQL superuser login.

## Local billing helper

The optional [Bash helper](../scripts/database/setup_local_billing.sh) uses the active Python environment or `PYTHON`, Django local settings, an explicit loopback database name and an authorized schema owner. It derives the runtime role from Django. The owner password is prompted privately. Use only an isolated local database with no forwarding to other services. Review the plan first.

```bash
bash scripts/database/setup_local_billing.sh --plan LOCAL_DATABASE OWNER_ROLE
```

After separate approval, stop Django and all writers. With psql installed, replace `--plan` with `--apply` and confirm the database name. This migrates through the Stripe checkout table when pending, applies [checkout privileges](../scripts/database/grants/stripe_checkout.sql), migrates billing to its current leaf and applies [plan privileges](../scripts/database/grants/subscription_plans.sql). The runtime then checks tenant setup and catalog access. Other apps and base grants remain separate prerequisites. Failure can leave earlier stages committed. Review the current migration plan and permissions before retrying. Never run this against production.

## Registration and induction rollout

Review the new `organization_app.0003`, `role_app.0003`, `gate_app.0002`, `privacy_app.0001`, `visitor_app.0001–0003`, and `induction_app.0001–0004` migrations as one graph. They add visit purposes, guard capability/assignment/reference tables, registration configuration and evidence, and safety content/progress/attempts. New tenant tables have forced RLS, and related identifiers use composite tenant foreign keys. New schema and policies were exercised only in a disposable PostgreSQL test database; the application database remains unchanged.

After separate application migration approval, run `python manage.py migrate --plan`, then the reviewed `python manage.py migrate` as schema owner while writers are stopped. Apply [gate grants](../scripts/database/grants/phase1_gate_security.sql) and [registration grants](../scripts/database/grants/registration_induction.sql) with `psql -v runtime_role=YOUR_RUNTIME_ROLE -f SCRIPT_PATH`. These extend, rather than replace, existing directory/role/organization/billing grants. Keep the runtime login without ownership, schema creation, superuser or BYPASSRLS. Existing administrator templates need the explicitly selected, audited upgrade in the [gate contract](contracts/gate-security.md) before they can delegate security.gate. It has not been run on application data.

Private uploads use the backend private_uploads directory, which is ignored by Git and has no media URL. Files use mode 0600 and directories 0700. Production storage, malware scanning, cleanup/retention and storage allowance integration remain pending; existing production browser routes remain disabled. Approved tenant notices and safety configuration are required for production activation. See [registration contract](contracts/visitor-registration.md).

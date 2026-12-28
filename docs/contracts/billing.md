# Plans and trial subscriptions

Task 13 implements the initial platform catalog and onboarding trial. The pilot uses immutable pricing, monthly or annual cycles, a three-letter uppercase currency field and a trial duration of 0–90 days. Zero disables trials. These limits are implementation choices for review. Currency format is checked without verifying that the currency exists. There are no predefined prices, automatic charges or recurring payment instructions.

## Enable locally after review

The following steps require a separately approved database deployment. Keep the feature disabled and stop application traffic during the schema and privilege transition. The restricted Django runtime must never own the tables or run migrations.

1. Review `billing_app.0002_catalog_trials` and `0003_trial_isolation` and the output of `python manage.py migrate --plan` with an authorized schema owner. Review dependencies before applying the billing target. The second migration adds a restrictive tenant policy. The runtime needs SELECT on the new trial table before normal directory traffic resumes.
2. After approval, the schema owner can run `python manage.py migrate billing_app 0003_trial_isolation` on the intended development database. Wait for Django to create the new permission. Reversing the schema migration would remove catalog and subscription data. Disabling the feature is safer for application rollback.
3. Apply these restricted grants in the local development database as its authorized owner. Keep the paid evidence table read-only for the application.

```sql
GRANT SELECT, INSERT ON billing_app_plan, billing_app_trialsubscription TO vms_runtime;
GRANT UPDATE (tenant_id) ON billing_app_trialsubscription TO vms_runtime;
```

4. Grant the approved account the individual billing permission. Run only in the intended local development database. This statement checks the existing provider grant and can safely be repeated.

```sql
INSERT INTO user_app_user_user_permissions (user_id, permission_id)
SELECT u.id, p.id
FROM user_app_user u
CROSS JOIN auth_permission p
JOIN django_content_type c ON c.id = p.content_type_id
WHERE u.email = 'admin@vms.com' AND u.is_active AND u.is_staff
  AND c.app_label = 'billing_app' AND c.model = 'plan'
  AND p.codename = 'manage_billing'
  AND EXISTS (
    SELECT 1 FROM user_app_user_user_permissions g
    JOIN auth_permission r ON r.id = g.permission_id
    JOIN django_content_type t ON t.id = r.content_type_id
    WHERE g.user_id = u.id AND t.app_label = 'tenant_app'
      AND t.model = 'companyapplication' AND r.codename = 'manage_companies'
  )
ON CONFLICT (user_id, permission_id) DO NOTHING;
```

5. Configure `VMS_BILLING_ENABLED=true` in the private backend environment, restart Django with the restricted role and sign in again. Check both management flags on GET `/api/v1/auth/me/`. The billing flag defaults to false. Production browser routes remain disabled.
6. Choose **Plans and pricing → Create a plan**. Enter approved terms including at least one module and positive trial days. Under **Company applications → Pending → Review application**, select a plan and confirm **Start free trial**. The trial starts immediately. Refresh if needed. Enter a decision reason and use **Approve and activate** separately. Activation can send an invitation to the nominated administrator. Use only authorized recipients.

## API contract

All routes use the [standard response envelope](responses.md), browser authentication, no-store responses and CSRF for writes. Paths are relative to `/api/v1/billing/`. The catalog requires active staff with an individual `billing_app.manage_billing` permission. Application subscriptions require both that grant and `tenant_app.manage_companies`. Group membership and superuser status alone are insufficient.

| Operation | Result |
|---|---|
| GET plans/?page=1 | 200 with newest 20 plans and has_next |
| POST plans/ | 201 with terms and generated id. Use a new code to change terms. |
| GET subscriptions/{application_id}/ | 200 with status, plan_code, starts_at and ends_at. Paid provider references stay private. |
| POST subscriptions/{application_id}/ | Send only plan_id. Returns 201 on creation or 200 for the same trial without extending it. |

Plan input requires name, lowercase code, decimal price with two fractional digits at most, currency, cycle, trial_days, branch_limit, monthly_visit_limit and modules. Use visitors, appointments or reports. Both limits must be positive integers. The API rejects client-provided dates, actor, approval or payment fields. Expect 400 for malformed input, 401 for missing authentication, 403 for missing grants, 404 for an unavailable application, 409 for conflicting terms or ineligible trials and 503 for storage or isolation failures.

## Invariants and verification

- An application lock serializes activation and trial starts. A unique application key prevents repeat trials. Actor and request identifiers are recorded. Billing and company review remain separate decisions.
- Status is pending, trial, active, scheduled, expired or revoked. Time windows include the start and exclude the end. The first trusted paid record takes precedence even when revoked or expired. Paid writers must lock the same application. This implementation does not accept payment confirmations from a browser.
- Provisioning links a trial to a single tenant in the activation transaction. The restrictive policy excludes expired trial companies from membership access unless current paid evidence supersedes the trial. Provider review remains available. Directory enforcement persists with the billing UI disabled. There is no background tenant status rewrite.
- Before enabling real use, test migrations, grants and rollback on isolated PostgreSQL. Test simultaneous trial requests and activation, disabled plans, denied roles, two-company isolation, expiry at the boundary, replacement by paid evidence, revocation and invitation delivery. Verify provider access after sign-in and refresh.
- Pending work includes trusted payment ingestion, paid-only tenant expiry enforcement, plan archival, plan changes, usage and module enforcement, renewals, invoicing, discounts, taxes and refunds. The catalog stores limits without enforcing them.

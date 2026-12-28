# Company onboarding and initial access

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

[Database setup](../tenant-setup.md) covers application permissions and RLS. Public registration reuses the existing schema.

## Public registration (Task 9)

Open [Register your company](http://localhost:5173/#register) while signed out. Configure [Gmail SMTP, private console preview or a local mail catcher](../local-mail.md) before testing. Use only controlled inboxes with Gmail. Restart Vite if the login page is stale. Both POSTs use JSON and the CSRF cookie and header from GET `/api/v1/auth/csrf/`. Neither requires a session. Responses are uncached.

Company and Location collect details in the browser. Previous step preserves the form while the page stays open. Reloading clears the draft. Contact sends the first request and Verify sends the second.

1. POST the same required company fields listed below to `/api/v1/tenants/registration/`. The 202 data object is `{"accepted": true, "expires_in": 600, "resend_after": 60}`. Both durations are seconds. The initial administrator receives a 12-character hexadecimal code valid for 10 minutes. No database writes or account lookup occur in this step.
2. POST `application` containing the same fields and `verification_code` to `/api/v1/tenants/registration/verify/`. The 201 data object is `{"status": "pending"}`. A verified email reserves a global identity with an unusable password or reuses an eligible account without changing credentials. The applicant, pending application and submission event commit together under applicant scope. No login, company, membership or role is granted. The existing signed-in flow remains available.

Use **Resend code** to repeat the first POST with identical normalized fields. After the mail backend accepts a resend, the new proof replaces the previous proof for those details. Delivery failure preserves the old unexpired proof. HTTP 429 includes Retry-After in seconds. The address cooldown and per-IP limit both apply. No code is returned by the API.

The cache holds a keyed digest of normalized inputs and the code, never the raw application or code. Successful verification consumes that proof before the transaction. An invalid, changed, expired or reused proof returns 400. A conflicting company code or ineligible administrator returns 409. After a conflict or database failure, request a fresh code. Mail or isolation failure returns 503. Development allows five send requests per IP per hour, one per address per minute and ten verification attempts per IP per minute. Excess requests return 429.

Use a single Django development process. Its local memory cache loses codes on restart. Before enabling production, validate a shared cache with atomic consumption, distributed abuse protection, email delivery and retention for pending applications. Test concurrent verification, rollback on conflict, existing account preservation and isolation with PostgreSQL. The production route remains disabled.

## Company time zone

Both registration forms use the required **Company time zone** dropdown. Public GET `/api/v1/tenants/time-zones/` returns a sorted `timezones` array from the server’s installed IANA database. The list excludes machine-specific entries and is cached in memory until the Django process restarts. The browser suggests its local zone if supported, matching aliases when possible. Select the company location if different. If loading fails, retry before submitting.

Both APIs validate the submitted identifier against the same list and return HTTP 400 for arbitrary text such as `ABC`. The label Kolkata (Asia) represents `Asia/Kolkata`. The application retains the identifier for future local reports and exports. Stored timestamps remain UTC.

## Signed-in registration

Task 7 extends the [company directory](tenants.md). Sign in and select **Company applications**. The self-service form registers the signed-in account as initial administrator. Provider-assisted applications may nominate an existing or new administrator by email. No applicant gains company access by submitting a form.

## Finding a verified registration

A public 201 triggers a best-effort [email receipt](../local-mail.md) after commit. The confirmation screen keeps the normalized company code for reference. Missing email does not mean the submission failed. Do not reapply after confirmation.

Sign in with the existing verified account, open **Company applications** and search by company code or name. A new applicant cannot sign in until invited. An authorized provider can search the same screen and open **Review application** to check plan validation. Pending submissions do not appear in the active company picker.

## Platform dashboard

When GET `/api/v1/auth/me/` returns `can_manage_companies: true`, the client opens Company applications on sign-in and session restoration. My companies switches to the normal membership directory without granting any membership. Refresh after a permission change. Provider authorization runs again for every list and decision.

GET `/api/v1/tenants/applications/` accepts optional `status` values pending, active, suspended and closed. Unknown statuses return 400. Provider responses include `data.totals` keyed by those four states. Counts include all matching search results before status selection and pagination. The regular `count` reflects the selected status. Unlinked applications count as pending. Applicant queries remain scoped to their own applications and omit totals, plan evidence and review details.

Review application shows the nominated administrator and billing state. A valid plan enables approval or reactivation. Record a reason for each decision. Lifecycle events are still append-only. This screen does not provide event history, modify billing evidence or grant provider permissions.

## Review and billing

Provider review requires an active staff user with an explicit individual Django permission `tenant_app.manage_companies` on CompanyApplication. A staff flag, Django superuser status, a group or a tenant role alone does not grant it. No permission is seeded automatically. Provider review is logged with an actor and request ID.

Applications remain pending until billing records a valid plan and a provider approves activation. Billing owns PlanValidation, a platform record keyed by application with a plan reference, validated_at, valid_until and optional revoked_at. A current [billing trial](billing.md) can qualify when there is no paid record and billing is enabled. Any paid record supersedes the trial. Future, expired or revoked paid evidence blocks activation and reactivation. The presenter cannot submit a plan or override that result. The local runtime has limited payment evidence writes for [sandbox reconciliation](stripe.md). The [Stripe sandbox](stripe.md) prepares trusted paid evidence from verified events. Billing writers must lock the corresponding application before changing evidence, in the same transaction, to serialize with activation. Trial-linked directory access expires under the billing policy. Checkout-linked access also has a restrictive expiry policy after the Stripe migrations.

A provider can suspend an active tenant without a valid plan. A suspended company disappears from normal membership selection and protected operations. Only reactivation can restore it. Closing accounts and destructive operations are outside this task.

## API

Use the access JWT under `/api/v1/tenants/applications/`. Responses are uncached.

| Method and relative path | Behavior |
|---|---|
| GET root | Company name or code search via search and page. Returns can_manage, count, next, previous and results. Applicants see their own summaries. Providers see review details and plan_valid. |
| POST root | Submit the required fields below. Returns 201 with id, name, code, status and created_at. |
| POST {id}/activate/ | Provider approval after billing validation. Provisions once and returns the current summary on retry. |
| POST {id}/suspend/ | Suspend an active company. Repeating the operation leaves it suspended. |
| POST {id}/reactivate/ | Recheck billing and restore a suspended company. |

Required fields are name, legal_name, code, industry, address, city, state, postcode, country, contact_name, contact_email, contact_phone, admin_email, timezone and date_format. Use a slug for code, an IANA time zone and YYYY-MM-DD, DD/MM/YYYY or MM/DD/YYYY for date formatting. Code uniqueness ignores surrounding spaces and case. Industry is free text until an approved catalogue exists. Provider decisions accept only a nonblank reason of up to 300 characters.

Invalid inputs return 400, unauthenticated calls 401, denied actions 403 and missing applications 404. A duplicate code, invalid transition, ineligible administrator or missing plan validation returns 409. Registration is limited to five submissions per authenticated user per hour in development. Missing tables or row security block processing with 503.

## Provisioning and invitations

Activation locks the application, creates the company and membership, links the submitted settings, provisions [Client Super Admin](roles.md) with explicit grants, and records lifecycle and role events in one transaction. Existing active users retain their passwords. New administrators have an unusable password until they accept the invitation. Inactive identities cannot be reactivated through onboarding.

After commit, Django sends an invitation through the [configured mail service](../local-mail.md). Use only synthetic accounts. The link passes the proof through a URL fragment which React removes. POST `/api/v1/auth/accept-invitation/` with CSRF, uid, token and new_password. A separate proof domain prevents use as a reset token. A valid invitation expires after 30 minutes and can set a password once. Success returns 200 with empty data and requires a fresh login. Forgot password can resend setup to a pending invitee. Delivery uses a post-commit callback and is not guaranteed during an outage.

## Activation checklist

- Review the company application, lifecycle event, account invitation and billing validation models. Apply only approved Django migrations, including the frozen directory, role and [onboarding policies](../../src/tenant_app/rls.py) in dependency order. No schema or policies were applied by Task 7.
- Restrict the runtime role to the necessary operations. For onboarding, grant application SELECT and INSERT plus UPDATE on tenant_id, company INSERT and status updates, membership INSERT, event INSERT only, and only the documented local payment grants. See [billing grants](billing.md) for the catalog and trial tables. Use a non-owner without BYPASSRLS. Keep provider grants separate from tenant assignments.
- Verify with two synthetic companies and an isolated PostgreSQL database. Check provider and applicant visibility, billing expiry and revocation, concurrent activation, rollback on failed role grants, one-use links, mail retries, suspended access and reactivation. Confirm the UI fetches a fresh directory when leaving the applications screen.
- Production routes remain disabled. External billing, real email delivery, usage reporting, live branch setup and PostgreSQL verification remain pending.

# Company onboarding and initial access

After cancelling hosted Checkout, reopen the private payment link and resume the automatically selected plan and billing cycle. Use Resume payment if the link expired. Cancellation alone grants no membership.

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

[Database setup](../tenant-setup.md) covers application permissions and RLS. Review the [paid onboarding migrations and runtime grants](billing.md) before release.

## Provider invitation

POST `/api/v1/tenants/invitations/` requires an active staff superuser or staff with explicit `manage_companies`. Send only `name`, `code` and `admin_email`. Registration and invitation normalize company whitespace and lowercase the slug and email. Company names must contain 2–200 characters. Codes accept 1–64 ASCII letters, digits, underscores and hyphens. Invalid or extra fields and already reserved codes return 400.

HTTP 202 with `data.accepted=true` means the mail backend accepted the message. The public registration link grants no access and reserves no code. The default actor throttle allows 20 requests per hour. Recipient cooldown is 60 seconds across administrators. HTTP 429 carries Retry-After. HTTP 503 on delivery failure releases the recipient cooldown. The service logs the outcome with actor and request IDs and excludes the address and company details. Collect these logs centrally in deployed environments.

## Public registration

Open [Register your company](http://localhost:5173/register) while signed out. Configure [Gmail SMTP, private console preview or a local mail catcher](../local-mail.md) before testing. Use only controlled inboxes with Gmail. Restart Vite if the login page is stale. All public registration POSTs use JSON and the CSRF cookie and header from GET `/api/v1/auth/csrf/`. Neither requires a session. Responses are uncached.

Company and Location collect details in the browser. Previous step preserves the form while the page stays open. Reloading clears the draft. React checks a valid company code after a 450 ms typing pause and on Continue. A pending response for an older value cannot overwrite a newer edit.

POST `/api/v1/tenants/registration/check-code/` with only `code` (1–64 ASCII letters, digits, underscore or hyphen). The server trims and lowercases it. HTTP 200 returns `data.available = true`. The lookup does not reserve a code. The limit is 30 checks per minute per IP. An unavailable policy or database returns 503.

Apply the reviewed `tenant_app.0005_registration_code_lookup` migration before enabling this release. It adds exact-match SELECT policies for the transaction-local normalized code on applications and tenants. The API discloses availability only. Check the runtime role with `check_tenant_setup`. Reversing the migration disables the lookup. Validate isolation with unrelated codes and a reused database connection.

The check, email request and final database uniqueness conflict return HTTP 409 with `data.code = company_code_taken` and `data.errors.code`. A known duplicate stops before email dispatch. A conflict during verification returns the customer to the Company step. The database constraints remain authoritative for concurrent requests.

1. POST the same required company fields listed below to `/api/v1/tenants/registration/`. The 202 data object is `{"accepted": true, "expires_in": 600, "resend_after": 60}`. Both durations are seconds. The initial administrator receives a six-digit numeric code valid for 10 minutes. No database writes or account lookup occur in this step.
2. POST `application` containing the same fields and `verification_code` as a six-character ASCII digit string including leading zeroes to `/api/v1/tenants/registration/verify/`. The 201 data object includes `status: pending_payment` and a signed `payment_token`. A verified address reserves an identity with an unusable password. Re-verifying the same pending email and company code reopens the saved application without overwriting details. Existing credentialed users, staff and attempts to add another company are rejected. No session or company membership is granted at this stage.
3. React sends the token to the [offers and checkout endpoints](billing.md). The receipt includes a seven-day link in the URL fragment. The browser removes the fragment and keeps the token in memory. Treat it as private. A cancelled payment leaves registration pending. For a duplicate, **Resume payment** posts `code` and `admin_email` to `/api/v1/tenants/registration/resume/`. A valid request returns 202 with `data.accepted = true` whether or not a pending record matches. Only the stored matching administrator receives a new link. The limits are five requests per IP per hour and one per address per minute.

Use **Resend code** to repeat the verification email POST with identical normalized fields. After the mail backend accepts a resend, the new proof replaces the previous proof for those details. Delivery failure preserves the old unexpired proof. HTTP 429 includes Retry-After in seconds. The address cooldown and per-IP limit both apply. No code is returned by the API.

The cache holds a keyed digest of normalized inputs and the code, never the raw application or code. An atomic cache claim serializes submissions for each normalized draft. Five incorrect six-digit guesses invalidate the issued code. Malformed input, missing proofs, concurrent claims and transaction failures consume no guesses. A successful resend starts a new budget. The separate IP throttle counts requests regardless of outcome. The proof is removed after the registration transaction commits. An invalid, changed, expired or reused proof returns 400. A conflicting company code or ineligible administrator returns 409. After a database rollback the same unexpired proof can be retried. Mail or isolation failure returns 503. Development allows five send requests per IP per hour, one per address per minute and ten verification attempts per IP per minute. Excess requests return 429.

Use a single Django development process. Its local memory cache loses codes on restart. Before enabling production, validate a shared cache with atomic consumption, distributed abuse protection, email delivery and retention for pending applications. Test concurrent verification, rollback on conflict, existing account preservation and isolation with PostgreSQL. The production route remains disabled.

## Company time zone

Registration uses the required **Company time zone** dropdown. Public GET `/api/v1/tenants/time-zones/` returns a sorted `timezones` array from the server’s installed IANA database. The list excludes machine-specific entries and is cached in memory until the Django process restarts. The browser suggests its local zone if supported, matching aliases when possible. Select the company location if different. If loading fails, retry before submitting.

Both public POSTs validate the submitted identifier against the same list and return HTTP 400 for arbitrary text such as `ABC`. The label Kolkata (Asia) represents `Asia/Kolkata`. The application retains the identifier for future local reports and exports. Stored timestamps remain UTC.

## Platform administration

Active staff superusers manage the platform without company membership. Other active staff need explicit company and billing grants for their respective operations. Companies supports search, status filtering, review, suspension and reactivation. Pending means waiting for payment. Customer users only see their own applications. Staff cannot manually approve a registration. An automatic renewal never reverses a manual suspension.

## API

Use the access JWT under `/api/v1/tenants/applications/`. Responses are uncached.

| Method and relative path | Behavior |
|---|---|
| GET root | Company name or code search via search and page. Sort by recent (default), oldest, name or name_desc. Returns can_manage, count, page_size, next, previous and results. Provider pages contain up to 20 rows and applicant pages up to 25. Applicants see their own summaries. Providers see review details and plan_valid. |
| POST {id}/suspend/ | Suspend an active company. Repeating the operation leaves it suspended. |
| POST {id}/reactivate/ | Recheck billing and restore a suspended company. |

Required fields are name, legal_name, code, industry, address, city, state, postcode, country, contact_name, contact_email, contact_phone, admin_email, timezone and date_format. Use a slug for code, an IANA time zone and YYYY-MM-DD, DD/MM/YYYY or MM/DD/YYYY for date formatting. Code uniqueness ignores surrounding spaces and case. Industry is free text until an approved catalogue exists. Provider decisions accept only a nonblank reason of up to 300 characters.

Invalid inputs return 400, unauthenticated calls 401, denied actions 403 and missing applications 404. A duplicate code, invalid transition, ineligible administrator or missing plan validation returns 409. Missing tables or row security block processing with 503.

## Provisioning and invitations

Activation locks the application, creates the company and membership, links the submitted settings, provisions [Client Super Admin](roles.md) with explicit grants, and records lifecycle and role events in one transaction. New administrators have an unusable password until they accept the invitation. Inactive identities cannot be reactivated through onboarding.

After commit, Django sends an invitation through the [configured mail service](../local-mail.md). Use only synthetic accounts. The link passes the proof through a URL fragment which React removes. POST `/api/v1/auth/accept-invitation/` with CSRF, uid, token and new_password. A separate proof domain prevents use as a reset token. A valid invitation expires after 30 minutes and can set a password once. Success returns 200 with empty data and requires a fresh login. Forgot password can resend setup to a pending invitee. Delivery uses a post-commit callback and is not guaranteed during an outage.

## Release checks

The former signed-in application creation and manual activation routes are retired. Deploy the matching frontend. Verify payment retries, duplicate and reordered events, failed provisioning rollback, invitation expiry and resend, cross-company denial and administrator suspension using isolated accounts. Review legacy pending applications before checkout. Automatic activation requires the applicant to be the verified administrator.

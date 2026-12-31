# VMS V9 — Phase 1 backend overview

**Step 7 progress — [Employee CSV import](../docs/contracts/employee-import.md).** Employees and hosts now has a shared Import CSV dialog and downloadable UTF-8 template. The shared file/attachment uploader supports drag-and-drop, selected-file details, replace/remove controls and inline errors. Result screens now provide an enabled corrected-file action and directory setup links; uppercase employment statuses are accepted. CSV parsing accepts common header labels and comma, semicolon or tab separators. Up to 100 rows and 256 KiB are accepted; valid rows are created and row errors are shown. Duplicate codes, including repeats within the file, are rejected without overwriting records. Tenant/branch permissions, plan limits and audit writes reuse employee maintenance. 71 database-free backend tests, 20 temporary PostgreSQL checks and 77 frontend tests passed; type-check, lint and build passed. No migrations or packages were added. Browser import acceptance, direct XLSX import, visitor masters, gate QR and guard assignments remain pending.

**Current local foundation verification — [results and commands](../docs/foundation-verification.md).** Django checks passed; all recorded migrations are applied and there are no planned migration operations. The restricted runtime role passed directory setup and role/organization/gate RLS metadata checks. 71 database-free backend tests, 20 synthetic PostgreSQL checks and 77 frontend tests passed; frontend type-check, lint and build also passed. Temporary fixtures verified authentication and two-company/branch boundaries without changing application records. Browser acceptance, full deployed-policy verification and pilot approval remain pending. Earlier task notes below describe historical implementation status; migration-pending statements do not describe this verified local database. Next: numbered step 7 organization/gate completion, then step 8 visitor registration.

**Task 17.1 — Onboarding and checkout corrections.** Invitations and registration share company validation. Provider invitations are audited and limited to 20 requests per hour per administrator and one per recipient per minute. Registration uses a six-digit code valid for ten minutes with five incorrect guesses per issue. A completed resend replaces the old code. Checkout resumes on the reserved plan and cycle. Switching cycles allows comparison only while reserved. Local billing automation now lives under `scripts/database/` in the backend.

**Task 17 — Company workspace.** The company workspace uses a desktop sidebar and a mobile drawer with account controls in the footer. The header shows breadcrumbs and API status. Directory and role links follow server permissions. Company applications and Billing retain their own routes. A single active membership opens automatically after server verification. Company administrators see active organization counts, purchased limits, paid or grace dates and Stripe portal access. Branch users see scoped records. Organization and role tools have separate navigation. Platform management remains separate. Deploy the read-only `GET /api/v1/tenants/{tenant_id}/dashboard/` endpoint before the frontend. No schema or package changes are required.

**Task 16 — Sandbox verification.** Reviewed the four billing column grants and published two existing monthly offers. The registration check detected a duplicate company code. The existing pending application resumed by email. Cancelling Stripe Checkout left the company pending and retrying reused the session. A signed replay test with mocked persistence confirmed a single activation call. Stripe confirmed the USD 30 monthly sandbox invoice. Three events produced one activation, one membership and one client administrator grant. Email setup and first sign-in succeeded. The return page directs the user to their inbox and sign-in. It does not report real-time settlement. A new registration using a previously unused inbox and annual billing remain unverified.

**Company code validation.** Deploy the reviewed `tenant_app.0005_registration_code_lookup` policies before the API and React update. Run `python manage.py check_tenant_setup` under the restricted runtime role. Registration checks the company code on the first step and again before sending mail. A duplicate highlights Company code and preserves the draft. Choose Resume payment to request a replacement link for a pending application. Test concurrent submissions, case variants, stale responses and the mobile error state.

**Task 15 — Paid self-service onboarding.** Register while signed out, verify the administrator email and choose a published monthly or annual plan. The private email link resumes pending payment for seven days. A verified [Stripe subscription](../docs/contracts/stripe.md) provisions the company and its administrator automatically. The email setup link lets the administrator set a password once within 30 minutes. Each customer email belongs to one company. Platform super admins use Companies and Plans and pricing without a personal company. No free trials or manual approval.

**Deployment and verification.** Coordinate both releases. Review the [schema, grants and catalog instructions](../docs/contracts/billing.md) before enabling payment. Publish eligible offers after checking prices and limits. Test [registration](../docs/contracts/onboarding.md), cancelled checkout, duplicate settlement, invitation recovery, renewal grace, expiration and suspension with restricted PostgreSQL and Stripe sandbox. Existing subscribers keep their plan terms. Live payments remain disabled.

**Email delivery — [Gmail SMTP setup](../docs/local-mail.md).** Verification, application receipts, invitations and recovery share HTML and plain-text templates. Resume checkout from the receipt or use **Companies** as a platform administrator to find the registration. New administrators receive a setup link only after activation. Set `VMS_EMAIL_MODE=smtp` for Gmail and run `python manage.py check_local_mail --gmail` to verify authentication without sending mail. Use `VMS_EMAIL_MODE=console` for a private, interactive development preview without delivery. Local catcher mode remains the default.

**Task 11 — [Verification email and resend](../docs/local-mail.md).** Check the local catcher with `python manage.py check_local_mail`. Django supplies expiry and resend timing to React. Test replacement, delivery failure, retry limits and expiry using synthetic accounts. The local mail catcher is an optional separate setup.

**Task 10 — [Response format and session expiry](../docs/contracts/responses.md).** Deploy both clients and server together. Each JSON response has success, message and data. Empty actions now use HTTP 200. Completed authentication returns access and refresh tokens. Access lasts 15 minutes and the refresh deadline is seven days from login. Check errors, automatic rotation, expiry and replay before rollout.

**Task 8 — [Organization settings](../docs/contracts/masters.md).** Branches, departments, designations, employee hosts, gates and branch grants are connected to React. [Database setup and 503 diagnostics](../docs/tenant-setup.md) cover the prepared migrations and the restricted runtime role. No migrations were applied. Live isolation checks, imports and gate QR workflows remain pending.

**Task 6 — [Tenant roles and permissions](../docs/contracts/roles.md).** Development APIs and React support permission discovery, role lists, custom role creation and grant or revoke operations. Database activation and live verification remain pending.

**Task 5 — [Company selection](../docs/contracts/tenants.md).** The authenticated directory and React selector require active memberships, the tenant schema and enforced PostgreSQL RLS. The policy definitions are prepared only. A role that bypasses RLS receives 503. Live isolation verification remains pending.

**Task 4 — [Password recovery and MFA](../docs/contracts/recovery.md).** Development APIs and React forms are connected. The schema adds authenticator and recovery-code tables and a session flag. Review and apply migrations before using login, including existing accounts. MFA needs PyOTP, cryptography and a dedicated Fernet key. Reset emails use the configured mail backend. Live verification remains pending.

**Task 3 — Development sessions.** [Login, refresh, identity and logout](../docs/contracts/session.md) are wired to React. PostgreSQL schema approval, runtime checks and live browser verification remain open. Production authentication and tenant grants remain pending.

**Task 2 — Identity and sign-in layout.** The [global identity decision](../docs/decisions/global-identity.md) establishes one email per account with a single customer membership. Django uses the normalized email identifier. Task 3 connects the form to session issuance.

**Task 1 connectivity** — Local development reads the backend root `.env` as a fallback for shell variables. Test and production settings remain isolated from this file. The [health probes](../docs/contracts/health.md) and React connection screen precede sign-in. The developer reported connectivity. Independent live verification remains open.

Phase 1 delivers the visitor journey from registration through check-out. The first working milestone is a Django and React sign-in flow. A controlled pilot for 2–5 companies follows once the core journey passes the release checks.

## Backend structure

Use one Django app per domain under `src/`, such as `user_app`, `visitor_app` and `audit_app`. Keep `models/`, `views/`, `serializers/`, `services/` and `selectors/` beside `urls.py`. Keep API versioning in the public URL configuration.

Create app-level files only when needed. Collect all custom exceptions for an app in its `exception.py`. Apply the same rule to `filters.py`, `enums.py`, `constants.py`, `validators.py` and `permissions.py`. Follow [AGENTS.md §6](../AGENTS.md#6-standard-django-application-structure) for the full list.

## Early pilot

- Set up Django, DRF, PostgreSQL and versioned REST contracts. Connect the React shell to the API.
- Deliver sign-in, session restoration and logout first. Complete recovery, configurable TOTP, roles, tenant isolation and branch access before pilot use.
- Provision companies, organization masters and gates. Protect shared PostgreSQL tables with tenant keys and row-level security (RLS).
- Support smartphone and assisted registration, consent, safety induction, host decisions and QR passes.
- Record entry, exit and re-entry. Supply core reports, audit history, privacy controls and required pilot entitlements.

## Remaining Phase 1 work

- Expand branch operations, host tools, appointments, invitations and notifications.
- Complete document, contractor, watchlist, asset, material and vehicle workflows.
- Add emergency roll calls, incidents, shifts and offline gate synchronization.
- Finish subscriptions, billing, branding, support, reporting and privacy requests.

## Release readiness

For every change, update all affected documentation in the same task, including the paired frontend documents when shared behavior changes. Follow [AGENTS.md §42](../AGENTS.md#42-documentation-standards).

Follow the [implementation plan](Phase1-Implementation-Plan.md) alongside [frontend Phase 1](../../VMS-Frontend/Project_docs/Phase1.md). Each step closes when the API and its screen work together, including denied and failed requests. Verify isolation, admission integrity, recovery and the complete visitor journey before pilot approval. Review pilot evidence before wider rollout.

Scope follows the VMS V9 BRD v1.0, PRD v1.0 and Detailed Development Specification v3.0, section 17.

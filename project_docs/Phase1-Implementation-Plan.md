# VMS V9 — Phase 1 backend implementation plan

**Step 7 progress — [Employee CSV import](../docs/contracts/employee-import.md).** Employees and hosts now has a shared Import CSV dialog and downloadable UTF-8 template. The shared file/attachment uploader supports drag-and-drop, selected-file details, replace/remove controls and inline errors. Result screens now provide an enabled corrected-file action and directory setup links; uppercase employment statuses are accepted. CSV parsing accepts common header labels and comma, semicolon or tab separators. Up to 100 rows and 256 KiB are accepted; valid rows are created and row errors are shown. Duplicate codes, including repeats within the file, are rejected without overwriting records. Tenant/branch permissions, plan limits and audit writes reuse employee maintenance. 71 database-free backend tests, 20 temporary PostgreSQL checks and 77 frontend tests passed; type-check, lint and build passed. No migrations or packages were added. Browser import acceptance, direct XLSX import, visitor masters, gate QR and guard assignments remain pending.

**Current local foundation verification — [results and commands](../docs/foundation-verification.md).** Django checks passed; all recorded migrations are applied and there are no planned migration operations. The restricted runtime role passed directory setup and role/organization/gate RLS metadata checks. 71 database-free backend tests, 20 synthetic PostgreSQL checks and 77 frontend tests passed; frontend type-check, lint and build also passed. Temporary fixtures verified authentication and two-company/branch boundaries without changing application records. Browser acceptance, full deployed-policy verification and pilot approval remain pending. Earlier task notes below describe historical implementation status; migration-pending statements do not describe this verified local database. Next: numbered step 7 organization/gate completion, then step 8 visitor registration.

**Task 17.1 — Onboarding and checkout corrections.** Invitations and registration share company validation. Provider invitations are audited and limited to 20 requests per hour per administrator and one per recipient per minute. Registration uses a six-digit code valid for ten minutes with five incorrect guesses per issue. A completed resend replaces the old code. Checkout resumes on the reserved plan and cycle. Switching cycles allows comparison only while reserved. Local billing automation now lives under `scripts/database/` in the backend. Verify invitation denial, cooldown and delivery failure, OTP expiry, resend, replay and database retry, and both monthly and annual reservations. Complete a browser run after restoring the frontend dependencies. Review local database setup separately before applying any changes.

**Task 17 — Company workspace.** The company workspace uses a desktop sidebar and a mobile drawer with account controls in the footer. The header shows breadcrumbs and API status. Directory and role links follow server permissions. Company applications and Billing retain their own routes. A single active membership opens automatically after server verification. Company administrators see active organization counts, purchased limits, paid or grace dates and Stripe portal access. Branch users see scoped records. Organization and role tools have separate navigation. Platform management remains separate. Deploy the read-only `GET /api/v1/tenants/{tenant_id}/dashboard/` endpoint before the frontend. No schema or package changes are required. Verify automatic entry, empty and denied states, navigation, logout and fresh permissions after switching. Local Chrome verified administrator entry and navigation. Include a second tenant and a restricted branch user in pre-release isolation testing.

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

**Task 2 — Identity and sign-in layout.** The [global identity decision](../docs/decisions/global-identity.md) establishes one email per account with a single customer membership. Django uses the normalized email identifier. Task 3 connects the form to session issuance. Verify serializer and manager behavior, then test PostgreSQL uniqueness and canonical formatting after migration approval.

**Task 1 connectivity** — The [health probes](../docs/contracts/health.md) and React connection screen precede sign-in. The developer reported connectivity. Independent live verification remains open. This covers parts of steps 2–4. Verify the request ID, sanitized 503 response, independent liveness and recovery through the frontend before closing this task.

**Status** — In progress. Checkboxes track delivered and verified behavior. Steps 1–14 cover the pilot for 2–5 companies. Steps 15–23 complete Phase 1.

## How to use this plan

Use the same step number as the [frontend plan](../../VMS-Frontend/Project_docs/Phase1-Implementation-Plan.md) in sibling checkouts. See the [overview](Phase1.md), [BRD](VMS_V9_BRD_v1.0.pdf), [PRD](VMS_V9_PRD_v1.0.pdf), [development specification](VMS_V9_Detailed_Development_Specification_v3.0%20%281%29.pdf) and [engineering rules](../AGENTS.md). PR numbers refer to the PRD.

## Implementation rules for every step

Use `src/<domain>_app/` with sibling `models/`, `views/`, `services/`, `selectors/` and `serializers/` packages. Keep `urls.py` at the app root. Configure the public HTTP prefix in `config/urls.py` without creating API or version directories.

Before adding a definition, check the owning app for an existing implementation. Create each file beside `urls.py` when its first consumer needs it. Use [AGENTS.md §6](../AGENTS.md#6-standard-django-application-structure) as the source of truth.

| App-level files | Phase 1 use |
|---|---|
| `exception.py` | Collect all custom domain exceptions for that app. Map them to safe HTTP errors centrally. |
| `enums.py`, `constants.py` | Define statuses and choices in enums. Keep reusable fixed limits and defaults in constants. |
| `validators.py`, `permissions.py` | Centralize reusable input checks and authorization policies respectively. |
| `filters.py`, `managers.py` | Apply allowed filters to authorized querysets. Keep reusable model queries in managers or querysets. |
| `tasks.py`, `signals.py` | Delegate background work to services. Use signals only for justified integration hooks. |
| `apps.py`, `admin.py` | Configure application hooks and restricted Django admin access as needed. |

### Integration checklist

1. Compare the current screen and API before starting. Record the method, path, fields, validation, permissions, status codes and a synthetic success and error example in the versioned OpenAPI contract. Agree on missing business rules before adding persistent fields.
2. **API first** — Deliver the endpoint and PostgreSQL tests, update the typed React service, wire the actual screen, then remove temporary fixtures from the live path.
3. **UI first** — Map each form field, filter and action to the contract. Implement the missing API with server validation and authorization. Replace the mock adapter and run the same screen against Django. Resolve mismatches in both repositories together.
4. Track API, UI and integrated verification separately in the same work item with both change references. Verify loading, empty, success, invalid, denied, expired and retry states as applicable. Leave the step open while either side uses mocks.
5. For tenant data, pass verified actor and tenant explicitly. Use scoped selectors, service transactions, tenant-aware constraints and RLS under a restricted runtime role. Test two tenants and two branches, direct API requests, scope changes and stale browser responses. Check rollback, duplicate submissions, audit privacy and query bounds.
6. Review migrations, run Django checks, API tests, frontend type checks, lint and build, then record actual results. Obtain separate authorization for deployment and production operations.
7. Before closing any step, update all affected documentation in the same task per [AGENTS.md §42](../AGENTS.md#42-documentation-standards). Check both phase plans, setup instructions and API examples against the implementation. Verify links and report any outstanding documentation gaps.

## First integration — project setup and basic authentication

Start with steps 1–4 and the basic session portion of step 5. Use synthetic local identities only. Keep tenant business routes unavailable until membership, RLS and permission checks pass. Do not enable password-only access for an account requiring MFA.

**Browser contract** — Use a same-origin /api/v1/ proxy. Hold access JWTs in memory and rotating refresh JWTs in a restricted HttpOnly cookie with Secure in production. Require CSRF validation on cookie-backed writes and login. Never put credentials in URLs, browser persistence or logs.

| Request under /api/v1/ | React action | Expected result |
|---|---|---|
| GET auth/csrf/ | Initialize form or reload | 200 with CSRF token for X-CSRFToken |
| POST auth/login/ | Submit email and password | 200 with both tokens and refresh cookie. 202 when MFA is required |
| GET auth/me/ | Load authenticated shell | 200 with safe identity and authorized context only |
| POST auth/refresh/ | Restore on reload or recover once from expiry | 200 with both tokens and rotated cookie, 401 clears session |
| POST auth/logout/ | Sign out | 200 after revocation and cookie removal |
| POST auth/forgot-password/ | Request recovery | 202 with identical response for known and unknown email |
| POST auth/reset-password/ | Submit single-use proof and new password | 200 and revoke prior sessions |
| POST auth/mfa/verify/ | Complete challenge | 200 only after verified TOTP or unused recovery code |

The last three routes complete step 5 after the basic flow. Confirm tenant selection and production session and MFA policies before rollout. Map 400 field errors, generic 401, 403 denial and 429 retry guidance to the form. Use message and data.code, data.errors and data.request_id for API failures.

**First acceptance run** — Open React, submit invalid credentials, sign in successfully, load the protected identity view, reload, expire access during two requests, verify one refresh, log out and reload. Confirm the old refresh fails and the next user sees no previous data. Test unavailable API and CSRF rejection. Record the API test and browser evidence together.

## Milestone A — Early live pilot

### 1. Confirm the pilot scope and contracts

**PR-46, PR-48–50 · Requires** product, design, backend and operations representatives. **Backend files** — `docs/architecture`, `docs/contracts`.

- [ ] Map actors, tenant boundaries, branch actions and failure responses before schema work.
- [ ] Walk through smartphone and assisted journeys with product and UI owners.

**Done when** each action has a contract owner and unresolved decisions are visible.

### 2. Establish engineering checks

**PR-49 · Requires** step 1 and tooling approval. **Backend files** — `pyproject.toml`, `requirements.txt`, `config/settings`, `.env.example`, `README.md`.

Local development reads the backend root `.env` as a fallback for shell variables. Test and production settings remain isolated from this file.

- [ ] Configure approved packages, local/test/production settings and isolated PostgreSQL. Define the custom user before first migration.
- [ ] Pair Django checks with frontend build and synthetic startup tests.

**Done when** missing production secrets stop startup and local setup is reproducible.

### 3. Build the application shell and shared UI

**PR-36, PR-49 · Requires** step 2, approved navigation, branding and starter cleanup. **Backend files** — `manage.py`, `config/urls.py`, `config/asgi.py`, `config/wsgi.py`.

- [ ] Bootstrap Django and expose minimal liveness and database readiness probes.
- [ ] Connect shell startup and outage states without rendering private data.

**Done when** a database outage fails readiness without leaking details.

### 4. Establish API access and server-state handling

**PR-04, PR-46, PR-49 · Requires** steps 2–3 and approved API conventions. **Backend files** — `config/urls.py`, `common/exceptions`, `common/pagination`.

- [ ] Publish versioned OpenAPI, bounded lists, request IDs and sanitized errors.
- [ ] Connect shared/services/api and test validation, permission denial and timeouts.

**Done when** the typed client handles real errors and discards stale scoped responses.

### 5. Implement sessions, MFA and permission checks

**PR-04–05 · Requires** step 4 and approved authentication design. **Backend files** — `src/user_app`, `src/role_app`, `src/audit_app`.

- [ ] Put custom authentication failures in `src/user_app/exception.py` and reusable role policies in `src/role_app/permissions.py` as needed. Verify that login errors do not reveal account existence.
- [ ] Create identity and revocable session records. Serialize refresh rotation, reject replay, limit attempts and audit without credentials. Complete reset, TOTP, recovery codes and scoped grants.
- [ ] Verify effective permissions, role creation, protected system roles, audit rollback and assignment revocation across two tenants with the restricted PostgreSQL role and React.
- [ ] Wire features/auth and pages/auth to the first contract. Coordinate concurrent refresh and discard late responses after logout.

**Done when** the first acceptance run passes plus MFA enforcement, reset, replay, direct denial and recovery tests.

### 6. Onboard companies and establish tenant boundaries

**PR-01–04 · Requires** step 5 and provisioning contracts. **Backend files** — `src/tenant_app`, `src/user_app`.

- [ ] Review and activate the directory policies through Django migrations. Verify tenant switching, stale responses, denied access and database connection reuse against the restricted runtime role.
- [ ] Verify single-use admin invitations, authorization and rejection of missing, expired or revoked billing evidence. Test concurrent retries against isolated PostgreSQL.
- [ ] Provision tenant and initial administrator atomically. Enforce code uniqueness, lifecycle, membership and tenant_id RLS with transaction-local scope. Restrict provider operations.
- [ ] Verify automatic paid activation and a single company per email. Confirm suspended access is denied even after renewal.

**Done when** duplicate activation creates one tenant and pooled connections cannot leak scope.

### 7. Configure organization masters and gates

**PR-06–07 · Requires** step 6. **Backend files** — `src/organization_app`, `src/gate_app`.

- [ ] Add branch, department, designation, host and gate relationships with scoped uniqueness and matching tenant constraints.
- [ ] Populate settings forms and selectors from permitted active records.

**Done when** inactive masters and out-of-branch gate writes fail through the API.

### 8. Build configured registration, consent and assisted entry

**PR-08–10, PR-34, PR-36 · Requires** step 7 and approved notice, field and upload rules. **Backend files** — `src/visitor_app`, `src/privacy_app`.

- [ ] Validate configured fields server-side, bind public registration to scoped opaque links and record notice version and consent atomically.
- [ ] Submit smartphone and assisted forms including private uploads, retries and consent refusal.

**Done when** both paths enforce mandatory fields and repeated submissions cannot duplicate a visit.

### 9. Implement mandatory safety induction

**PR-15 · Requires** step 8 and approved safety content. **Backend files** — `src/induction_app`.

- [ ] Persist required safety content versions and completion evidence. Guard dependent transitions.
- [ ] Wire progress, completion and interrupted induction recovery.

**Done when** skipping the screen cannot bypass required completion.

### 10. Deliver approvals and essential email notifications

**PR-11, PR-31 · Requires** steps 8–9, workflow rules and email delivery integration. **Backend files** — `src/approval_app`, `src/notification_app`.

- [ ] Lock the pending decision, verify host scope and expiring proof, audit once and enqueue durable email after commit.
- [ ] Connect approve and reject actions, expired links and retry feedback.

**Done when** conflicting decisions yield one outcome and rollback sends no email.

### 11. Issue and display digital visitor passes

**PR-13 · Requires** step 10 and the pass service. **Backend files** — `src/pass_app`.

- [ ] Bind an opaque QR reference to approved visit scope and validity. Enforce revocation without embedding personal data.
- [ ] Render the issued pass and verify it from security screens.

**Done when** expired, revoked and foreign passes are denied.

### 12. Record gate entry, exit and re-entry

**PR-14, PR-36 · Requires** step 11 and movement policy. **Backend files** — `src/access_control_app`, `src/visitor_app`.

- [ ] Validate gate, pass and movement rules inside an atomic transition. Constrain duplicate active entries and record movements.
- [ ] Connect scan, manual verification, exit and permitted re-entry with retry-safe requests.

**Done when** concurrent scans produce one authorized movement and a consistent audit trail.

### 13. Provide pilot reports, privacy controls and audit history

**PR-32, PR-34–35, PR-39 · Requires** steps 6–12 and agreed report definitions. **Backend files** — `src/report_app`, `src/privacy_app`, `src/audit_app`.

- [ ] Add scoped indexed dashboard queries, protected history and retention controls. Bound exports and audit access.
- [ ] Define report filters in `src/report_app/filters.py` and audit history filters in `src/audit_app/filters.py` when those screens support filtering. Test that filters cannot expand tenant or branch access.
- [ ] Reconcile displayed counts with synthetic visits and test restricted downloads.

**Done when** two-tenant totals match and restricted fields stay private.

### 14. Validate and launch the controlled pilot

**PR-47–49 · Requires** steps 1–13, owner sign-off and separate release authorization. **Backend files** — `docs/runbooks`, `tests/integration`.

- [ ] Rehearse migration, restoration, outage handling and pilot entitlements. Gate unfinished modules.
- [ ] Run both full journeys with pilot staff, capture load and isolation results and obtain release authorization.

**Done when** 2–5 companies have approved support arrangements and no blocking admission, isolation, payment or recovery issues.

## Milestone B — Complete Phase 1

### 15. Complete multi-branch, host and communication workflows

**PR-02–04, PR-12, PR-31, PR-36 · Requires** steps 6, 7 and 10. **Backend files** — `src/organization_app`, `src/notification_app`.

- [ ] Expand branch grants, host queries, branding and approved communication preferences.
- [ ] Connect branch switching and host inbox with scoped notifications.

**Done when** a branch change cannot expose previous inbox records.

### 16. Add appointments and invitations

**PR-18–19 · Requires** steps 8, 10 and 15. **Backend files** — `src/appointment_app`, `src/invitation_app`.

- [ ] Constrain schedule and invitation validity, cancellation and redemption.
- [ ] Connect host scheduling and visitor acceptance screens.

**Done when** expired invitations and concurrent duplicate redemption are rejected.

### 17. Complete document collection, contractors and watchlists

**PR-16–17, PR-24 · Requires** steps 8–12 and approved access, expiry and override policies. **Backend files** — `src/document_app`, `src/contractor_app`, `src/watchlist_app`.

- [ ] Store private metadata, expiry, eligibility and authorized override evidence.
- [ ] Connect upload, review and restricted override actions.

**Done when** expired proof and unauthorized access fail with audited outcomes.

### 18. Track personal assets, materials and vehicles

**PR-20–23 · Requires** steps 10–12 and item master definitions. **Backend files** — `src/asset_app`, `src/material_app`, `src/vehicle_app`.

- [ ] Link scoped item and vehicle movements to visits with reconciliation constraints.
- [ ] Wire declarations, gate verification and discrepancy views.

**Done when** retries preserve quantities and unresolved discrepancies follow approved policy.

### 19. Deliver emergency, incident and shift operations

**PR-25–27 · Requires** steps 12–13 and site safety procedures. **Backend files** — `src/muster_app`, `src/incident_app`, `src/shift_app`.

- [ ] Persist scoped roll-call snapshots, incident history and shift handovers.
- [ ] Reconcile emergency rosters and handover screens against gate records.

**Done when** simultaneous updates preserve history and branch isolation.

### 20. Implement basic offline gate operations

**PR-37 · Requires** steps 12 and 19, approved device storage policy and backend synchronization contract. **Backend files** — `src/access_control_app`, `src/sync_app`.

- [ ] Deduplicate per-device events, reauthorize each queued operation and persist explicit conflict outcomes.
- [ ] Connect offline queue, reconnect, logout and tenant-change handling.

**Done when** replay is idempotent and changed permissions prevent unauthorized sync.

### 21. Complete subscriptions, billing and support

**PR-02, PR-28–30, PR-38–39 · Requires** steps 6, 13 and 15, commercial policies and provider integrations. **Backend files** — `src/billing_app`, `src/support_app`.

- [ ] Store decimal amounts, entitlements and scoped tickets. Verify and deduplicate payment callbacks and reconcile outcomes.
- [ ] Connect plan, invoice, branding and ticket screens.

**Done when** repeated callbacks never charge twice and private tickets remain isolated.

### 22. Complete reporting, exports and privacy requests

**PR-32–35, PR-39 · Requires** steps 13 and 15–21. **Backend files** — `src/report_app`, `src/privacy_app`.

- [ ] Stream bounded exports, expire private downloads and track authorized privacy actions and retention exceptions.
- [ ] Connect filters, export status and privacy request workflows.

**Done when** download permissions are rechecked and retention actions have evidence.

### 23. Verify full P1 readiness and approve wider rollout

**PR-39, PR-46–50 · Requires** pilot results and all remaining P1 deliverables. **Backend files** — `docs/runbooks`, `tests/security`, `tests/integration`.

- [ ] Reconcile PR-01–39 and P1 portions of PR-46–50. Review query budgets, recovery and migration rollback.
- [ ] Run the complete browser regression suite with pilot feedback and record release decisions.

**Done when** all mandatory evidence is accepted and wider rollout has separate authorization.

## Outside Phase 1

Defer PR-40–45 and later PR-46 work, including advanced automation, public integration APIs, dedicated mobile apps and advanced offline features. Exclude zones, enterprise SSO, parking management and access-control hardware integrations.

# VMS V9 — Phase 1 backend overview

**Task 14 — Platform workspace and [Stripe sandbox](../docs/contracts/stripe.md).** Keep the full-width admin workspace separate from sign-in sizing. Use the dashboard navigation, selectable status cards, responsive company rows and inline review. Check phone and desktop widths, keyboard navigation, empty states and retries on every UI change. If the directory fails after a migration, verify runtime grants with `python manage.py check_tenant_setup`.

Local Django uses the existing restricted database account. After the documented schema and grants are in place, add only `STRIPE_SECRET_KEY` in the private backend environment for sandbox Checkout. The development server sets up the portal and polls Stripe. The browser return cannot confirm payment. Check the directory separately from basic API connectivity. Applications lists registrations, while My companies shows active memberships only. Verify settlement, renewals, cancellation and expiry with a sandbox account before rollout.

**Task 13 — [Plans and trial subscriptions](../docs/contracts/billing.md).** Local billing uses the plan tables and an explicit application permission. The portal and paid Checkout require a sandbox key. Open Plans and pricing to create immutable terms. Under Company applications, review a pending application and confirm one free trial. The clock starts at confirmation. Approval remains separate. Paid activation requires trusted payment evidence. Verify expiry, isolation, retries and permission denial before rollout. Live gateway verification, usage enforcement, renewals and invoice workflows remain pending.

**Task 12 — [Platform dashboard](../docs/contracts/onboarding.md).** Deploy both API changes before the frontend. Authorized providers land on Company applications after sign-in or session restoration. Search by name or code and select a status card to filter. Review application shows the nominated administrator and plan validation. My companies opens the separate membership directory. Verify provider and applicant visibility, permission revocation, pagination and billing-gated decisions. Live payment verification, invitation administration, audit history display and end-to-end browser testing remain pending.

**Email delivery — [Gmail SMTP setup](../docs/local-mail.md).** Verification, application receipts, invitations and recovery share HTML and plain-text templates. After public verification, search **Company applications** by code with the applicant account or an authorized provider account. New administrators receive a setup link only after activation. Set `VMS_EMAIL_MODE=smtp` for Gmail and run `python manage.py check_local_mail --gmail` to verify authentication without sending mail. Use `VMS_EMAIL_MODE=console` for a private, interactive development preview without delivery. Local catcher mode remains the default.

**Task 11 — [Verification email and resend](../docs/local-mail.md).** Check the local catcher with `python manage.py check_local_mail`. Django supplies expiry and resend timing to React. Test replacement, delivery failure, retry limits and expiry using synthetic accounts. The local mail catcher is an optional separate setup.

**Task 10 — [Response format and session expiry](../docs/contracts/responses.md).** Deploy both clients and server together. Each JSON response has success, message and data. Empty actions now use HTTP 200. Completed authentication returns access and refresh tokens. Access lasts 15 minutes and the refresh deadline is seven days from login. Check errors, automatic rotation, expiry and replay before rollout.

**Task 9 — [Public company registration](../docs/contracts/onboarding.md).** Open Register your company before signing in. The form groups Company, Location, Contact and Verify into four steps. Choose the company time zone from the server list for future local reports. Verify the administrator email to submit a pending application. This reuses the existing schema and grants no access. Choose Gmail, console preview or a local mail catcher and test expiry, duplicate submission and approval with synthetic data. Billing validation and provider approval are still required.

**Task 8 — [Organization settings](../docs/contracts/masters.md).** Branches, departments, designations, employee hosts, gates and branch grants are connected to React. [Database setup and 503 diagnostics](../docs/tenant-setup.md) cover the prepared migrations and the restricted runtime role. No migrations were applied. Live isolation checks, imports and gate QR workflows remain pending.

**Task 7 — [Company onboarding](../docs/contracts/onboarding.md).** Signed-in registration and authorized provider review are connected to React. Applications remain pending until billing validates a plan and a provider approves activation. New administrators receive single-use invitations. Paid evidence ingestion, schema activation, SMTP and live verification remain pending.

**Task 6 — [Tenant roles and permissions](../docs/contracts/roles.md).** Development APIs and React support permission discovery, role lists, custom role creation and grant or revoke operations. Database activation and live verification remain pending.

**Task 5 — [Company selection](../docs/contracts/tenants.md).** The authenticated directory and React selector require active memberships, the tenant schema and enforced PostgreSQL RLS. The policy definitions are prepared only. A role that bypasses RLS receives 503. Live isolation verification remains pending.

**Task 4 — [Password recovery and MFA](../docs/contracts/recovery.md).** Development APIs and React forms are connected. The schema adds authenticator and recovery-code tables and a session flag. Review and apply migrations before using login, including existing accounts. MFA needs PyOTP, cryptography and a dedicated Fernet key. Reset emails use the configured mail backend. Live verification remains pending.

**Task 3 — Development sessions.** [Login, refresh, identity and logout](../docs/contracts/session.md) are wired to React. PostgreSQL schema approval, runtime checks and live browser verification remain open. Production authentication and tenant grants remain pending.

**Task 2 — Identity and sign-in layout.** The [global identity decision](../docs/decisions/global-identity.md) establishes one email per account with separate tenant memberships. Django uses the normalized email identifier. Task 3 connects the form to session issuance.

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

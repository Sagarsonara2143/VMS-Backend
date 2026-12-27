# VMS V9 — Phase 1 backend overview

**Task 6 — [Tenant roles and permissions](../docs/contracts/roles.md).** Development APIs and React support permission discovery, role lists, custom role creation and grant or revoke operations. Protected Client Super Admin provisioning, database activation, organization-level scope and live verification remain pending.

**Task 5 — [Company selection](../docs/contracts/tenants.md).** The authenticated directory and React selector require active memberships, the tenant schema and enforced PostgreSQL RLS. The policy definitions are prepared only. A role that bypasses RLS receives 503. Live isolation verification, company provisioning and branch scope remain pending.

**Task 4 — [Password recovery and MFA](../docs/contracts/recovery.md).** Development APIs and React forms are connected. The schema adds authenticator and recovery-code tables and a session flag. Review and apply migrations before using login, including existing accounts. MFA needs PyOTP, cryptography and a dedicated Fernet key. Local reset delivery needs an SMTP catcher. Live verification remains pending.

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

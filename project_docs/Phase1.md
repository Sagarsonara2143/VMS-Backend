# VMS V9 — Phase 1 backend overview

**Task history** — Completed tasks are recorded in the [documentation update log](../docs/doc-update-log.md). Do not add task summaries here.

Phase 1 delivers the visitor journey from registration through check-out. The first working milestone is a Django and React sign-in flow. A controlled pilot for 2–5 companies follows once the core journey passes the release checks.

## Backend structure

Use one Django app per domain under `src/`, such as `user_app`, `visitor_app` and `audit_app`. Keep `models/`, `views/`, `serializers/`, `services/` and `selectors/` beside `urls.py`. Keep API versioning in the public URL configuration.

Create app-level files only when needed. Collect all custom exceptions for an app in its `exception.py`. Apply the same rule to `filters.py`, `enums.py`, `constants.py`, `validators.py` and `permissions.py`. Follow [ai_coding_rules.md §6](../ai_coding_rules.md#6-standard-django-application-structure) for the full list.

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

For every change, update all affected documentation in the same task, including the paired frontend documents when shared behavior changes. Follow [ai_coding_rules.md §42](../ai_coding_rules.md#42-documentation-standards).

Follow the [implementation plan](Phase1-Implementation-Plan.md) alongside [frontend Phase 1](../../VMS-Frontend/Project_docs/Phase1.md). Each step closes when the API and its screen work together, including denied and failed requests. Verify isolation, admission integrity, recovery and the complete visitor journey before pilot approval. Review pilot evidence before wider rollout.

Scope follows the VMS V9 BRD v1.0, PRD v1.0 and Detailed Development Specification v3.0, section 17.

# Documentation update log

One entry for every code or documentation change, newest first. This is the only place for task history.

## Entry format

```text
## YYYY-MM-DD — Task title [~N,NNN tokens]

**Changed:** what changed in behavior or structure
**Why:** the reason
**Files:** main code files
**Docs:** documents updated
**Migration:** command for the developer to run, or none
**Verification:** exact commands and results, or "not run" with the reason
**Follow-up:** open work, risks or frontend changes, or none
**Tokens (rough estimate):** Plan N · Input N · Output N · Docs N · Chat N
```

Token figures are rough estimates for comparing tasks, not measurements. Leave them out if there is no basis for an estimate.

---

## 2026-12-31 — Employee CSV import merged into project standards

**Changed:** Merged `main` into `project-standards`. This adds the create-only employee CSV import by Chitranshi Gourana, the local verification script and a clear error when `check_tenant_setup` cannot reach the database. Import accepts comma, semicolon and tab files, common column names and any letter case for status. Fixed four Ruff findings without changing behavior.
**Why:** Bring the new feature under the project standards.
**Files:** `src/organization_app/`, `config/settings/base.py`, `scripts/verification/verify_local_foundation.py`, `src/tenant_app/management/commands/check_tenant_setup.py`
**Docs:** `docs/contracts/employee-import.md`, `docs/foundation-verification.md`, `docs/modules/organization.md`, `docs/README.md`, `docs/TASK-ROUTER.md`, `docs/testing/README.md`. Task history from the README and phase documents was not carried over.
**Migration:** none
**Verification:** `ruff check .`, `python manage.py check`, `python scripts/check_docs.py` and `makemigrations --check --dry-run` passed. `pytest -m "not postgres"`: 153 passed. `pytest -m postgres`: 69 passed on a temporary PostgreSQL 18, in four parallel parts. `verify_local_foundation.py` was not run, because it uses the local development database.
**Follow-up:** Excel import and browser acceptance of the import are open.

---

## 2026-12-31 — GitHub check for tests

**Changed:** GitHub Actions runs Ruff, the Django, migration and documentation checks, and all tests on every pull request and on pushes to `main`. The PostgreSQL tests use a restricted role.
**Why:** The completion rule was only a written instruction. The developer approved an automatic check.
**Files:** `.github/workflows/tests.yml`
**Docs:** `docs/testing/README.md`
**Migration:** none
**Verification:** The workflow file parses, and its commands passed on Windows on a clean copy with freshly installed dependencies and a temporary PostgreSQL 18: 140 tests without a database and 57 `postgres` tests, the latter split into three parallel parts. It has not run on GitHub or Linux.
**Follow-up:** Push and confirm the first run. An administrator must then require both jobs in a branch rule on `main`, or a failed check will not block merging.

---

## 2026-12-31 — Edge cases added to the mandatory test scenarios

**Changed:** Boundary values, null fields, missing optional fields and empty results are now listed as mandatory test scenarios.
**Why:** This was the only scenario in Morinox Rule 18 that VMS did not state explicitly.
**Files:** none
**Docs:** `AGENTS.md`, `docs/testing/README.md`
**Migration:** none
**Verification:** `python scripts/check_docs.py` passed. No code changed, so no tests were run.
**Follow-up:** none

---

## 2026-12-31 — Local database migrated, setup documents updated

**Changed:** The setup guide now separates the owner login for migrations from the restricted application login, and explains the `permission denied for schema public` error. Contract documents no longer describe activation as pending.
**Why:** `migrate` was run with the application role from `.env` and failed. The guide did not show how to switch logins.
**Files:** none
**Docs:** `docs/tenant-setup.md`, `docs/contracts/tenants.md`, `docs/contracts/roles.md`, `docs/contracts/masters.md`
**Migration:** migrations and grants applied by the developer to the local database. No new migration
**Verification:** `python manage.py check_tenant_setup` first failed because the application role had no grants. After the developer applied them, it passed and `showmigrations` listed nothing unapplied. A read-only query found every documented grant present, and confirmed that the role is not a superuser, cannot bypass RLS, cannot create tables and owns none. Before that, the same migrations and grants were rehearsed on a temporary PostgreSQL 18, where the check also passed. `python scripts/check_docs.py` passed. No code changed, so no tests were run.
**Follow-up:** Browser checks, concurrent requests and complete workflows under the restricted role remain unverified. This entry covers the local database only.

---

## 2026-12-31 — Tenant isolation tests, list filter fix and strict completion rule

**Changed:** Added PostgreSQL isolation tests for roles, onboarding, organization, gates and billing, using two companies created through the real services. Fixed the organization lists: leaving out `active` returned only inactive records, and now returns both. A task is now complete only when its tests are written, run and passing.
**Why:** Mocked tests could not prove row-level security. The new tests exposed the list defect, which hid active records in the frontend settings panel.
**Files:** `src/organization_app/serializers/masters.py`, `src/tenant_app/tests/companies.py`, `src/billing_app/tests/samples.py`, `test_isolation.py` in `role_app`, `tenant_app`, `organization_app` and `billing_app`, `src/organization_app/tests/test_masters.py`, `src/billing_app/tests/test_payments.py`
**Docs:** `AGENTS.md`, `ai_coding_rules.md`, `docs/testing/README.md`, `docs/contracts/masters.md`, `docs/templates/change-update-checklist.md`, `docs/modules/` (billing, organization, role, tenant), `.claude/commands/finish-task.md`
**Migration:** none
**Verification:** On a temporary local PostgreSQL 18 with a restricted role, `python -m pytest -m postgres` passed all 57 tests, run as three parallel parts. `python -m pytest -m "not postgres"` 140 passed. `ruff check .`, `python manage.py check` and `python scripts/check_docs.py` passed. With nine policies deliberately opened in throwaway databases, the isolation tests failed in all four apps, as they should.
**Follow-up:** Runtime role grants, concurrent requests and the trial linking policy are still not tested. The frontend needs no change for the list fix, but its settings panel has not been checked in a browser.

---

## 2026-12-31 — pytest and Ruff added, test suite verified on PostgreSQL

**Changed:** Tests run with pytest and pytest-django. Database tests are marked `postgres` automatically, so the rest run without a server. Ruff checks errors, likely bugs, outdated syntax and security. Corrected `test_rotation_and_replay_revoke_session`, which did not expect the `can_manage_companies` and `can_manage_billing` flags that `me/` returns under the session contract. Removed two unused test imports and wrapped one long line. No behavior changed.
**Why:** Match the Morinox test setup and make checks quick to run. The outdated test had not been noticed because it needs PostgreSQL.
**Files:** `requirements-dev.txt`, `pyproject.toml`, `conftest.py`, `src/user_app/tests/test_session.py`, `src/role_app/constants.py`, `src/billing_app/tests/test_billing.py`, `src/tenant_app/tests/test_onboarding.py`
**Docs:** `AGENTS.md`, `README.md`, `ai_coding_rules.md`, `docs/testing/README.md`, `docs/templates/change-update-checklist.md`, `.claude/commands/finish-task.md`
**Migration:** none
**Verification:** `python -m pytest -m "not postgres"` 139 passed. `python -m pytest -m postgres` 8 passed on a temporary local PostgreSQL 18 with a restricted role, which also applied every migration. `ruff check .`, `python manage.py check` and `python scripts/check_docs.py` passed. `makemigrations --check --dry-run` found no missing migrations.
**Follow-up:** Role, onboarding, organization and billing RLS policies still have no database test.

---

## 2026-12-31 — AI instructions and documentation system aligned with Morinox

**Changed:** Added a short `AGENTS.md` that all AI tools share, and a `CLAUDE.md` that imports it. Moved the full standard to `ai_coding_rules.md` with the same section numbers. Added a task router, module and flow documents, a testing guide, templates, Claude commands, review agents and a documentation checker. Moved task history from the README and both phase documents into this log.
**Why:** The previous `AGENTS.md` was about 50 KB, more than some tools load. Task history was repeated in three files, and no document explained how the modules work together.
**Files:** `AGENTS.md`, `CLAUDE.md`, `ai_coding_rules.md`, `.claude/`, `scripts/check_docs.py`. No application code changed.
**Docs:** `README.md`, `docs/README.md`, `docs/TASK-ROUTER.md`, `docs/modules/`, `docs/flows/`, `docs/testing/`, `docs/templates/`, `project_docs/Phase1.md`, `project_docs/Phase1-Implementation-Plan.md`
**Migration:** none
**Verification:** `python scripts/check_docs.py` passed. Django checks and tests were run in the pytest entry above, once dependencies were installed.
**Follow-up:** Some contract documents still describe database activation as pending, although Task 16 records a sandbox run. Confirm the current state and update them.

---

## Earlier tasks

Moved unchanged from the README and phase documents. These entries were not dated. Statements about pending work describe the state when each was written.

**Task 17.1 — Onboarding and checkout corrections.** Invitations and registration share company validation. Provider invitations are audited and limited to 20 requests per hour per administrator and one per recipient per minute. Registration uses a six-digit code valid for ten minutes with five incorrect guesses per issue. A completed resend replaces the old code. Checkout resumes on the reserved plan and cycle. Switching cycles allows comparison only while reserved. Local billing automation now lives under `scripts/database/` in the backend. Verify invitation denial, cooldown and delivery failure, OTP expiry, resend, replay and database retry, and both monthly and annual reservations. Complete a browser run after restoring the frontend dependencies. Review local database setup separately before applying any changes.

**Task 17 — Company workspace.** The company workspace uses a desktop sidebar and a mobile drawer with account controls in the footer. The header shows breadcrumbs and API status. Directory and role links follow server permissions. Company applications and Billing retain their own routes. A single active membership opens automatically after server verification. Company administrators see active organization counts, purchased limits, paid or grace dates and Stripe portal access. Branch users see scoped records. Organization and role tools have separate navigation. Platform management remains separate. Deploy the read-only `GET /api/v1/tenants/{tenant_id}/dashboard/` endpoint before the frontend. No schema or package changes are required. Verify automatic entry, empty and denied states, navigation, logout and fresh permissions after switching. Local Chrome verified administrator entry and navigation. Include a second tenant and a restricted branch user in pre-release isolation testing.

**Task 16 — Sandbox verification.** Reviewed the four billing column grants and published two existing monthly offers. The registration check detected a duplicate company code. The existing pending application resumed by email. Cancelling Stripe Checkout left the company pending and retrying reused the session. A signed replay test with mocked persistence confirmed a single activation call. Stripe confirmed the USD 30 monthly sandbox invoice. Three events produced one activation, one membership and one client administrator grant. Email setup and first sign-in succeeded. The return page directs the user to their inbox and sign-in. It does not report real-time settlement. A new registration using a previously unused inbox and annual billing remain unverified.

**Company code validation.** Deploy the reviewed `tenant_app.0005_registration_code_lookup` policies before the API and React update. Run `python manage.py check_tenant_setup` under the restricted runtime role. Registration checks the company code on the first step and again before sending mail. A duplicate highlights Company code and preserves the draft. Choose Resume payment to request a replacement link for a pending application. Test concurrent submissions, case variants, stale responses and the mobile error state.

**Task 15 — Paid self-service onboarding.** Register while signed out, verify the administrator email and choose a published monthly or annual plan. The private email link resumes pending payment for seven days. A verified [Stripe subscription](contracts/stripe.md) provisions the company and its administrator automatically. The email setup link lets the administrator set a password once within 30 minutes. Each customer email belongs to one company. Platform super admins use Companies and Plans and pricing without a personal company. No free trials or manual approval.

**Deployment and verification.** Coordinate both releases. Review the [schema, grants and catalog instructions](contracts/billing.md) before enabling payment. Publish eligible offers after checking prices and limits. Test [registration](contracts/onboarding.md), cancelled checkout, duplicate settlement, invitation recovery, renewal grace, expiration and suspension with restricted PostgreSQL and Stripe sandbox. Existing subscribers keep their plan terms. Live payments remain disabled.

**Email delivery — [Gmail SMTP setup](local-mail.md).** Verification, application receipts, invitations and recovery share HTML and plain-text templates. Resume checkout from the receipt or use **Companies** as a platform administrator to find the registration. New administrators receive a setup link only after activation. Set `VMS_EMAIL_MODE=smtp` for Gmail and run `python manage.py check_local_mail --gmail` to verify authentication without sending mail. Use `VMS_EMAIL_MODE=console` for a private, interactive development preview without delivery. Local catcher mode remains the default.

**Task 11 — [Verification email and resend](local-mail.md).** Check the local catcher with `python manage.py check_local_mail`. Django supplies expiry and resend timing to React. Test replacement, delivery failure, retry limits and expiry using synthetic accounts. The local mail catcher is an optional separate setup.

**Task 10 — [Response format and session expiry](contracts/responses.md).** Deploy both clients and server together. Each JSON response has success, message and data. Empty actions now use HTTP 200. Completed authentication returns access and refresh tokens. Access lasts 15 minutes and the refresh deadline is seven days from login. Check errors, automatic rotation, expiry and replay before rollout.

**Task 8 — [Organization settings](contracts/masters.md).** Branches, departments, designations, employee hosts, gates and branch grants are connected to React. [Database setup and 503 diagnostics](tenant-setup.md) cover the prepared migrations and the restricted runtime role. No migrations were applied. Live isolation checks, imports and gate QR workflows remain pending.

**Task 6 — [Tenant roles and permissions](contracts/roles.md).** Development APIs and React support permission discovery, role lists, custom role creation and grant or revoke operations. Database activation and live verification remain pending.

**Task 5 — [Company selection](contracts/tenants.md).** The authenticated directory and React selector require active memberships, the tenant schema and enforced PostgreSQL RLS. The policy definitions are prepared only. A role that bypasses RLS receives 503. Live isolation verification remains pending.

**Task 4 — [Password recovery and MFA](contracts/recovery.md).** Development APIs and React forms are connected. The schema adds authenticator and recovery-code tables and a session flag. Review and apply migrations before using login, including existing accounts. MFA needs PyOTP, cryptography and a dedicated Fernet key. Reset emails use the configured mail backend. Live verification remains pending.

**Task 3 — Development sessions.** [Login, refresh, identity and logout](contracts/session.md) are wired to React. PostgreSQL schema approval, runtime checks and live browser verification remain open. Production authentication and tenant grants remain pending.

**Task 2 — Identity and sign-in layout.** The [global identity decision](decisions/global-identity.md) establishes one email per account with a single customer membership. Django uses the normalized email identifier. Task 3 connects the form to session issuance. Verify serializer and manager behavior, then test PostgreSQL uniqueness and canonical formatting after migration approval.

**Task 1 connectivity** — The [health probes](contracts/health.md) and React connection screen precede sign-in. The developer reported connectivity. Independent live verification remains open. This covers parts of steps 2–4. Verify the request ID, sanitized 503 response, independent liveness and recovery through the frontend before closing this task.

**Setup status recorded in the README before this log existed.** The [health endpoints](contracts/health.md) are implemented. The developer reported connectivity. Independent live checks remain pending. The [global email identity](decisions/global-identity.md) replaces username login in the model definition. No schema change has been applied by this task. The React form uses the [development session API](contracts/session.md). The user and login session tables must exist before successful authentication. No migrations have been generated or applied by Task 3.

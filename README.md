# VMS-Backend

**Step 7 progress — [Employee CSV import](docs/contracts/employee-import.md).** Employees and hosts now has a shared Import CSV dialog and downloadable UTF-8 template. The shared file/attachment uploader supports drag-and-drop, selected-file details, replace/remove controls and inline errors. Result screens now provide an enabled corrected-file action and directory setup links; uppercase employment statuses are accepted. CSV parsing accepts common header labels and comma, semicolon or tab separators. Up to 100 rows and 256 KiB are accepted; valid rows are created and row errors are shown. Duplicate codes, including repeats within the file, are rejected without overwriting records. Tenant/branch permissions, plan limits and audit writes reuse employee maintenance. 71 database-free backend tests, 20 temporary PostgreSQL checks and 77 frontend tests passed; type-check, lint and build passed. No migrations or packages were added. Browser import acceptance, direct XLSX import, visitor masters, gate QR and guard assignments remain pending.

**Current local foundation verification — [results and commands](docs/foundation-verification.md).** Django checks passed; all recorded migrations are applied and there are no planned migration operations. The restricted runtime role passed directory setup and role/organization/gate RLS metadata checks. 71 database-free backend tests, 20 synthetic PostgreSQL checks and 77 frontend tests passed; frontend type-check, lint and build also passed. Temporary fixtures verified authentication and two-company/branch boundaries without changing application records. Browser acceptance, full deployed-policy verification and pilot approval remain pending. Earlier task notes below describe historical implementation status; migration-pending statements do not describe this verified local database. Next: numbered step 7 organization/gate completion, then step 8 visitor registration.

**Task 17.1 — Onboarding and checkout corrections.** Invitations and registration share company validation. Provider invitations are audited and limited to 20 requests per hour per administrator and one per recipient per minute. Registration uses a six-digit code valid for ten minutes with five incorrect guesses per issue. A completed resend replaces the old code. Checkout resumes on the reserved plan and cycle. Switching cycles allows comparison only while reserved. Local billing automation now lives under `scripts/database/` in the backend.

**Task 17 — Company workspace.** The company workspace uses a desktop sidebar and a mobile drawer with account controls in the footer. The header shows breadcrumbs and API status. Directory and role links follow server permissions. Company applications and Billing retain their own routes. A single active membership opens automatically after server verification. Company administrators see active organization counts, purchased limits, paid or grace dates and Stripe portal access. Branch users see scoped records. Organization and role tools have separate navigation. Platform management remains separate. Deploy the read-only `GET /api/v1/tenants/{tenant_id}/dashboard/` endpoint before the frontend. No schema or package changes are required.

**Task 16 — Sandbox verification.** Reviewed the four billing column grants and published two existing monthly offers. The registration check detected a duplicate company code. The existing pending application resumed by email. Cancelling Stripe Checkout left the company pending and retrying reused the session. A signed replay test with mocked persistence confirmed a single activation call. Stripe confirmed the USD 30 monthly sandbox invoice. Three events produced one activation, one membership and one client administrator grant. Email setup and first sign-in succeeded. The return page directs the user to their inbox and sign-in. It does not report real-time settlement. A new registration using a previously unused inbox and annual billing remain unverified.

**Company code validation.** Deploy the reviewed `tenant_app.0005_registration_code_lookup` policies before the API and React update. Run `python manage.py check_tenant_setup` under the restricted runtime role. Registration checks the company code on the first step and again before sending mail. A duplicate highlights Company code and preserves the draft. Choose Resume payment to request a replacement link for a pending application. Test concurrent submissions, case variants, stale responses and the mobile error state.

**Task 15 — Paid self-service onboarding.** Register while signed out, verify the administrator email and choose a published monthly or annual plan. The private email link resumes pending payment for seven days. A verified [Stripe subscription](docs/contracts/stripe.md) provisions the company and its administrator automatically. The email setup link lets the administrator set a password once within 30 minutes. Each customer email belongs to one company. Platform super admins use Companies and Plans and pricing without a personal company. No free trials or manual approval.

**Deployment and verification.** Coordinate both releases. Review the [schema, grants and catalog instructions](docs/contracts/billing.md) before enabling payment. Publish eligible offers after checking prices and limits. Test [registration](docs/contracts/onboarding.md), cancelled checkout, duplicate settlement, invitation recovery, renewal grace, expiration and suspension with restricted PostgreSQL and Stripe sandbox. Existing subscribers keep their plan terms. Live payments remain disabled.

**Email delivery — [Gmail SMTP setup](docs/local-mail.md).** Verification, application receipts, invitations and recovery share HTML and plain-text templates. Resume checkout from the receipt or use **Companies** as a platform administrator to find the registration. New administrators receive a setup link only after activation. Set `VMS_EMAIL_MODE=smtp` for Gmail and run `python manage.py check_local_mail --gmail` to verify authentication without sending mail. Use `VMS_EMAIL_MODE=console` for a private, interactive development preview without delivery. Local catcher mode remains the default.

**Task 11 — [Verification email and resend](docs/local-mail.md).** Check the local catcher with `python manage.py check_local_mail`. Django supplies expiry and resend timing to React. Test replacement, delivery failure, retry limits and expiry using synthetic accounts. The local mail catcher is an optional separate setup.

**Task 10 — [Response format and session expiry](docs/contracts/responses.md).** Deploy both clients and server together. Each JSON response has success, message and data. Empty actions now use HTTP 200. Completed authentication returns access and refresh tokens. Access lasts 15 minutes and the refresh deadline is seven days from login. Check errors, automatic rotation, expiry and replay before rollout.

**Task 8 — [Organization settings](docs/contracts/masters.md).** Branches, departments, designations, employee hosts, gates and branch grants are connected to React. [Database setup and 503 diagnostics](docs/tenant-setup.md) cover the prepared migrations and the restricted runtime role. No migrations were applied. Live isolation checks, imports and gate QR workflows remain pending.

**Task 6 — [Tenant roles and permissions](docs/contracts/roles.md).** Development APIs and React support permission discovery, role lists, custom role creation and grant or revoke operations. Database activation and live verification remain pending.

**Task 5 — [Company selection](docs/contracts/tenants.md).** The authenticated directory and React selector require active memberships, the tenant schema and enforced PostgreSQL RLS. The policy definitions are prepared only. A role that bypasses RLS receives 503. Live isolation verification remains pending.

**Task 4 — [Password recovery and MFA](docs/contracts/recovery.md).** Development APIs and React forms are connected. The schema adds authenticator and recovery-code tables and a session flag. Review and apply migrations before using login, including existing accounts. MFA needs PyOTP, cryptography and a dedicated Fernet key. Reset emails use the configured mail backend. Live verification remains pending.

See the [Phase 1 overview](project_docs/Phase1.md) and [paired implementation plan](project_docs/Phase1-Implementation-Plan.md).

## Application structure

Place each Django domain under `src/<domain>_app/`. Keep `urls.py` at the app root alongside `models/`, `views/`, `services/`, `selectors/` and `serializers/`. URL prefixes live in `config/urls.py`.

## Setup status

The [health endpoints](docs/contracts/health.md) are implemented. The developer reported connectivity. Independent live checks remain pending. The [global email identity](docs/decisions/global-identity.md) replaces username login in the model definition. No schema change has been applied by this task. The React form uses the [development session API](docs/contracts/session.md). The user and login session tables must exist before successful authentication. No migrations have been generated or applied by Task 3.

1. Review the proposed Python 3.12+ dependency ranges in `requirements.txt`. Resolve and lock approved versions in an isolated environment before installation. No lock has been generated.
2. Local management commands read the backend root `.env` automatically. Shell variables take precedence, including blank overrides. Use one KEY=value per line with optional matching quotes and comments on separate lines. No shell expansion occurs. Select a different settings module through the shell or --settings. Test and production profiles only use process configuration. Use separate local and test PostgreSQL credentials. Never use production credentials for development or tests.
3. After approval, install dependencies with `python -m pip install --timeout 120 -r requirements.txt`. Then run `python manage.py check` locally. Use `DJANGO_SETTINGS_MODULE=config.settings.test` with a dedicated test database environment for tests. ASGI and WSGI default to production settings which require explicit hosts and HTTPS.
4. Review existing account data, membership and RLS design before generating or applying migrations. Use synthetic accounts locally. Production login is disabled.

The sibling frontend checkout is expected at `../VMS-Frontend`. The sign-in layout includes the live connection check.

## Task 1 local checks

The active Python environment needs Django, Django REST Framework and psycopg. Dependency installation requires separate approval. Simple JWT is required for local and test authentication. Use Python 3.12+ and configure the keys listed in the sanitized template, with a nonblank secret and isolated local PostgreSQL credentials. Local hosts are localhost and 127.0.0.1. POSTGRES_PORT defaults to 5432 and must be between 1 and 65535.

With the dependencies available and local settings configured, run the following checks.

```sh
python manage.py check
python manage.py test config.test_health src.user_app.tests.test_identity --settings=config.settings.test
python manage.py runserver 127.0.0.1:8000
```

The probe suite uses SimpleTestCase and mocks the database cursor. No migration is needed for the health queries. Follow the [frontend instructions](../VMS-Frontend/README.md) and record the three [local acceptance cases](docs/contracts/health.md#local-acceptance).

### Company onboarding invitations

Authenticated platform providers can POST to /api/v1/tenants/invitations/ with
name, code, and admin_email. The endpoint uses manage_companies authorization,
normalizes company codes to lowercase, and sends a transactional onboarding email
through the configured Django email backend. A successful delivery returns
202 with accepted=true. Repeated invitations to the same address have a
60-second cooldown (429). Email delivery failure returns 503 and allows retry.

An invitation does not create or activate a company, reserve its code, or bypass
email verification. The recipient follows the registration link and enters the
company name and code included in the email. Standard registration, verification,
plan selection, and payment continue to apply. No migration is needed.

See the [invitation contract](docs/contracts/onboarding.md#provider-invitation) and [optional local billing helper](docs/tenant-setup.md#local-billing-helper). No setup script runs at application startup.

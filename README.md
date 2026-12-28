# VMS-Backend

**Task 14 — Platform workspace and [Stripe sandbox](docs/contracts/stripe.md).** Keep the full-width admin workspace separate from sign-in sizing. Use the dashboard navigation, selectable status cards, responsive company rows and inline review. Check phone and desktop widths, keyboard navigation, empty states and retries on every UI change. If the directory fails after a migration, verify runtime grants with `python manage.py check_tenant_setup`.

Local Django uses the existing restricted database account. After the documented schema and grants are in place, add only `STRIPE_SECRET_KEY` in the private backend environment for sandbox Checkout. The development server sets up the portal and polls Stripe. The browser return cannot confirm payment. Check the directory separately from basic API connectivity. Applications lists registrations, while My companies shows active memberships only. Verify settlement, renewals, cancellation and expiry with a sandbox account before rollout.

**Task 13 — [Plans and trial subscriptions](docs/contracts/billing.md).** Local billing uses the plan tables and an explicit application permission. The portal and paid Checkout require a sandbox key. Open Plans and pricing to create immutable terms. Under Company applications, review a pending application and confirm one free trial. The clock starts at confirmation. Approval remains separate. Paid activation requires trusted payment evidence. Verify expiry, isolation, retries and permission denial before rollout. Live gateway verification, usage enforcement, renewals and invoice workflows remain pending.

**Task 12 — [Platform dashboard](docs/contracts/onboarding.md).** Deploy both API changes before the frontend. Authorized providers land on Company applications after sign-in or session restoration. Search by name or code and select a status card to filter. Review application shows the nominated administrator and plan validation. My companies opens the separate membership directory. Verify provider and applicant visibility, permission revocation, pagination and billing-gated decisions. Live payment verification, invitation administration, audit history display and end-to-end browser testing remain pending.

**Email delivery — [Gmail SMTP setup](docs/local-mail.md).** Verification, application receipts, invitations and recovery share HTML and plain-text templates. After public verification, search **Company applications** by code with the applicant account or an authorized provider account. New administrators receive a setup link only after activation. Set `VMS_EMAIL_MODE=smtp` for Gmail and run `python manage.py check_local_mail --gmail` to verify authentication without sending mail. Use `VMS_EMAIL_MODE=console` for a private, interactive development preview without delivery. Local catcher mode remains the default.

**Task 11 — [Verification email and resend](docs/local-mail.md).** Check the local catcher with `python manage.py check_local_mail`. Django supplies expiry and resend timing to React. Test replacement, delivery failure, retry limits and expiry using synthetic accounts. The local mail catcher is an optional separate setup.

**Task 10 — [Response format and session expiry](docs/contracts/responses.md).** Deploy both clients and server together. Each JSON response has success, message and data. Empty actions now use HTTP 200. Completed authentication returns access and refresh tokens. Access lasts 15 minutes and the refresh deadline is seven days from login. Check errors, automatic rotation, expiry and replay before rollout.

**Task 9 — [Public company registration](docs/contracts/onboarding.md).** Open Register your company before signing in. The form groups Company, Location, Contact and Verify into four steps. Choose the company time zone from the server list for future local reports. Verify the administrator email to submit a pending application. This reuses the existing schema and grants no access. Choose Gmail, console preview or a local mail catcher and test expiry, duplicate submission and approval with synthetic data. Billing validation and provider approval are still required.

**Task 8 — [Organization settings](docs/contracts/masters.md).** Branches, departments, designations, employee hosts, gates and branch grants are connected to React. [Database setup and 503 diagnostics](docs/tenant-setup.md) cover the prepared migrations and the restricted runtime role. No migrations were applied. Live isolation checks, imports and gate QR workflows remain pending.

**Task 7 — [Company onboarding](docs/contracts/onboarding.md).** Signed-in registration and authorized provider review are connected to React. Applications remain pending until billing validates a plan and a provider approves activation. New administrators receive single-use invitations. Paid evidence ingestion, schema activation, SMTP and live verification remain pending.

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

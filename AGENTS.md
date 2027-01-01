# VMS Backend — AI Instructions

Entry point for every AI tool (Codex, Claude Code, Cursor and others). Keep this file under 12 KB so tools load all of it. Detail belongs in the linked documents.

VMS is a multi-tenant visitor management SaaS. This repository is the Django REST API. The React client is the sibling checkout `../VMS-Frontend`.

## Start every task here

1. Find the task in [docs/TASK-ROUTER.md](docs/TASK-ROUTER.md) and read only the documents it lists.
2. Read the code you will change and look for an existing helper before writing a new one.
3. For a non-trivial change, state the plan, assumptions and risks first. Ask when a business rule is missing.
4. Open the [ai_coding_rules.md](ai_coding_rules.md) sections named by the router. That file is the full standard.

## Stack and commands

Python 3.12+, Django 5.2, Django REST Framework, PostgreSQL with row-level security (RLS), Simple JWT, Stripe sandbox.

```bash
python -m pip install -r requirements-dev.txt             # needs approval
python manage.py check                                    # after every code change
ruff check .                                              # after every code change
python -m pytest -m "not postgres"                        # no database needed
python -m pytest -m postgres                              # needs isolated PostgreSQL
python manage.py runserver 127.0.0.1:8000
python manage.py migrate --plan                           # read-only
python manage.py check_tenant_setup                       # run as the restricted runtime role
python scripts/check_docs.py                              # after every documentation change
```

Use the virtual environment in `venv/`. These checks do not depend on each other, so run them at the same time. Required variables and database setup are in the [testing guide](docs/testing/README.md).

## Structure

| Path | Responsibility | Document |
|---|---|---|
| `src/user_app` | Global identity, sessions, MFA, recovery, account invitations | [user](docs/modules/user.md) |
| `src/tenant_app` | Companies, membership, onboarding, tenant scope | [tenant](docs/modules/tenant.md) |
| `src/role_app` | Tenant roles, permissions, assignments | [role](docs/modules/role.md) |
| `src/organization_app`, `src/gate_app` | Branches, departments, designations, employees, gates | [organization](docs/modules/organization.md) |
| `src/visitor_app`, `src/privacy_app`, `src/induction_app` | Configured visitor intake, consent, private files, safety evidence | [registration](docs/modules/registration.md) |
| `src/billing_app`, `integrations/payments` | Plans, Stripe checkout, paid access | [billing](docs/modules/billing.md) |
| `common`, `config` | Response envelope, errors, mail, request ID, settings | [platform](docs/modules/platform.md) |

Each app keeps `models/`, `serializers/`, `views/`, `services/` and `selectors/` as packages, with `urls.py`, `enums.py`, `constants.py`, `exception.py` (singular), `permissions.py` and `validators.py` beside them when needed.

- **Views** handle HTTP only: validate with a serializer, call a service, return the payload.
- **Services** hold business rules, transactions and audit writes. They never receive a request object.
- **Selectors** hold reusable scoped reads.
- **Serializers** validate input and list output fields explicitly. Write inputs extend `common.serializers.StrictInput`, which rejects unknown fields.

## Rules that must never be broken

**Tenant isolation**
- Tenant business operations run inside `role_app.services.access.authorized(...)` or a scope built on it, such as `master_scope`. It opens the transaction, sets the RLS scope, checks membership and loads permissions.
- Filter by `tenant_id` in the query as well. RLS is the second barrier, not the only one.
- Take the actor from the authenticated session. A tenant ID from the URL is a request to be verified, never proof of access.
- Evaluate querysets before the scope closes. Never return a lazy queryset from it.
- Fail closed with 503 when RLS is inactive. Never bypass, disable or work around it.

**API contract**
- Every JSON response is `{success, message, data}` as defined in the [response contract](docs/contracts/responses.md). Return the payload from the view and let `ApiJSONRenderer` wrap it. Never build the success envelope by hand.
- Raise a domain exception from the app's `exception.py` and map it to an HTTP status in the endpoint base class. Never expose exception text.
- A missing record and another tenant's record both return 404.

**Data**
- Writes that touch more than one row use one transaction. Keep network calls outside locks and transactions.
- Send email with `transaction.on_commit` when it depends on a write.
- Record audit events in the same transaction as the change.
- Master records are deactivated with `is_active`, not deleted.
- Money uses `DecimalField`. Timestamps are timezone-aware UTC.
- No magic values. Use `enums.py` and `constants.py`.

**Secrets and privacy**
- Never read `.env` or other files excluded by [.aiignore](.aiignore). Use `.env.example`.
- Never log or return passwords, tokens, verification codes, keys or personal data. Use synthetic data in tests and examples.

## Needs explicit approval first

- Running `makemigrations` or `migrate`. Share the command instead. Never edit a committed migration.
- Adding, upgrading or installing dependencies.
- Changing architecture, tenancy, authentication, authorization or a published API contract.
- Deleting functionality, large refactoring, CI/CD or infrastructure changes.
- Creating commits, pushing or deploying.

## Before you finish

**No task is complete until its tests are written, run and passing.** This has no size exception. If a required test fails or cannot run, report the task as *not complete*, with the reason. Never write "should work", "looks correct" or "tests can be added later".

1. Add or update permanent tests: success, edge cases, invalid input, denied access, other tenant and response shape. A bug fix needs a test that fails without the fix. Documentation-only changes need the check in step 5 instead.
2. Run `python manage.py check`, `ruff check .` and the relevant tests. Changes to queries, tenant scope, constraints or transactions also need the `postgres` tests, because mocked tests cannot prove them. Report the real output.
3. Complete the [change checklist](docs/templates/change-update-checklist.md) and update the affected module, flow and contract documents.
4. Add one entry to [docs/doc-update-log.md](docs/doc-update-log.md). Every code change needs one, whatever its size. Never put task history in the README or phase documents.
5. Run `python scripts/check_docs.py`.
6. If the API changed, check the frontend for consumers and name the follow-up work.

## Final report

State what changed and why, files affected, API and migration impact (with the command to run), security and tenant isolation impact, tests with actual results, documents updated, and remaining risks. Suggest missing APIs but do not build them without approval. Use the longer format in [ai_coding_rules.md §47](ai_coding_rules.md#47-final-response-format) for large changes.

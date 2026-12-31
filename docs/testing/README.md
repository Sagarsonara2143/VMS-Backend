# Testing guide

No task is complete until its tests are written, run and passing. Tests run with pytest and pytest-django. They are permanent and live with the code they cover. Rules are in [ai_coding_rules.md §35](../../ai_coding_rules.md#35-testing-standards).

## Requirements

Activate the virtual environment and install the tools with `python -m pip install -r requirements-dev.txt`.

Test settings do not read `.env`. Set these in the shell with synthetic local values: `DJANGO_SECRET_KEY` (at least 32 characters), `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`. They are required at startup even for tests that never open a connection. `POSTGRES_PORT` defaults to 5432.

Never point tests at a shared, staging or production database.

## Commands

| Command | Runs |
|---|---|
| `python -m pytest -m "not postgres"` | Tests that need no database |
| `python -m pytest -m postgres` | Tests that need PostgreSQL |
| `python -m pytest` | Everything |
| `python -m pytest src/role_app` | One app |
| `python -m pytest -k test_self_assignment_denied` | One test by name |
| `ruff check .` | Lint and basic security checks |
| `python manage.py check` | Django system check |
| `python manage.py makemigrations --check --dry-run` | Reports a model change without a migration. Writes nothing |

The two test groups, `ruff` and the Django check do not depend on each other. Run them at the same time to finish sooner.

The `postgres` group takes under a minute. To finish sooner, run apps in separate shells with a different `POSTGRES_DB` in each. Django creates and removes `test_<POSTGRES_DB>`, so runs that share a name collide.

`conftest.py` adds the `postgres` marker to every `TestCase` and `TransactionTestCase`. The database role must be able to create a database. It must not be a superuser or have `BYPASSRLS`, or `test_postgres` fails on purpose.

```sql
CREATE ROLE vms_test LOGIN CREATEDB NOSUPERUSER NOBYPASSRLS;
```

`scripts/verification/verify_local_foundation.py` runs a subset against the local development database, using temporary tables only. It is extra evidence and does not replace the `postgres` group. See [foundation verification](../foundation-verification.md).

## Where tests go

| Subject | Location | Base class |
|---|---|---|
| Endpoint, permission, serializer, service logic with a mocked boundary | `src/<app>/tests/test_<topic>.py` | `SimpleTestCase` |
| Queries, constraints, transactions, locking | The same folder | `TestCase` or `TransactionTestCase` |
| RLS policies and tenant isolation | `src/<app>/tests/test_isolation.py` | `CompanyTestCase` |
| Settings, health, email | `config/test_<topic>.py` | `SimpleTestCase` |

Name tests after the behavior, such as `test_self_assignment_denied`. Mock Stripe and email. Do not mock the database when the database behavior is what you are testing.

## GitHub check

`.github/workflows/tests.yml` runs on every pull request and on pushes to `main`. A failing step fails the check.

| Job | Runs |
|---|---|
| Quality and unit tests | Ruff, Django check, documentation check, tests without a database |
| Database and tenant isolation tests | Missing migration check and the `postgres` tests on PostgreSQL 18 with a restricted role |

It uses synthetic values only and needs no repository secrets. A failed check blocks merging only when both jobs are required by a branch rule on `main`, which a repository administrator sets on GitHub. Run the same commands locally before pushing.

## Tenant isolation tests

`CompanyTestCase` in `src/tenant_app/tests/companies.py` creates two active companies, `self.first` and `self.second`, through the real registration, checkout and settlement services. Only Stripe is replaced. Every new tenant-owned table needs a test built on it.

- `self.api(...)` calls a company route as one user. Pass `tenant_id` to request another company.
- `self.member(...)` adds a user with exactly the permissions you name.
- `scope(...)` sets chosen `vms.*` values and nothing else. Use it to prove a policy without the service's own filter.

Test both barriers: the API returns 404, and the policy hides or rejects the row when no ORM filter is applied.

## Mandatory scenarios

Cover each one that applies to the change.

| Area | Scenarios |
|---|---|
| Success | Valid request, correct status and response envelope |
| Edge cases | Boundary values, null fields, missing optional fields, empty results |
| Validation | Missing, invalid, oversized and unknown fields return 400 |
| Authentication | Anonymous returns 401, missing CSRF on public POST returns 403 |
| Permission | Each missing permission returns 403, no self-grant or escalation |
| Tenant isolation | Another company's ID returns 404 for read, write and related IDs |
| Branch scope | A branch user cannot reach another branch |
| Isolation failure | Inactive RLS returns 503 before any data is read |
| Data | Duplicate returns 409, failure rolls back everything, repeat is safe |
| Lists | Page size is limited, filters are validated, results stay in scope |
| Privacy | No secrets or internal errors in responses |
| Bug fix | A test that fails without the fix |

## Known gaps

- Tests connect as the table owner. They do not prove the narrower grants of the runtime role. Check those with `python manage.py check_tenant_setup`.
- Concurrent requests are not tested, including capacity limits, duplicate webhooks and assignment changes made at the same moment.
- The trial linking policy is not tested, because new trials are blocked.
- Ruff does not check migrations, import order or formatting.
- No coverage tool or type checker is configured. Adding them needs approval.

## Reporting

Record the exact command and result in the [update log](../doc-update-log.md). Write "not run" with the reason when a test could not run, and do not mark the task complete. For a larger test cycle, save a report as `docs/testing/<topic>-<YYYY-MM-DD>.md` with scope, environment, scenario table, bugs and remaining risks.

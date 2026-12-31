# Local foundation verification

This records the first priority from the Phase 1 review. It is local development
evidence, not pilot acceptance or production approval.

## Results

| Check | Result |
|---|---|
| Django system checks | Passed |
| Configured local PostgreSQL connection | Passed after granting the execution environment local network access |
| Recorded migrations | All applied; `migrate --plan` reports no planned operations |
| Runtime directory access and RLS check | Passed under the configured restricted application role |
| Role, organization and gate RLS metadata | Effective RLS and required policy names present on all eleven checked tables |
| Database-free backend contract tests | 71 passed, including employee import |
| Synthetic PostgreSQL foundation tests | 20 passed, including employee import |
| Frontend type-check, lint, tests and build | Passed; 77 tests |

The frontend build still reports its existing bundle-size warning.

## Reproduce the PostgreSQL checks

From the backend, with its existing virtual environment and local configuration:

```sh
venv/bin/python manage.py check
venv/bin/python manage.py check_tenant_setup
venv/bin/python manage.py showmigrations
venv/bin/python manage.py migrate --plan
venv/bin/python scripts/verification/verify_local_foundation.py
```

The verification script requires local settings, a direct loopback PostgreSQL
connection, a restricted database role and permission to create temporary tables.
It reads schema metadata and creates connection-local synthetic fixtures. It does
not create a database, apply migrations, alter persistent grants, flush tables,
copy application records or send external emails. Account fixture changes are
rolled back per test, and closing the connection removes temporary objects.

Seven account tests exercise CSRF, anonymous denial, login, HttpOnly cookie
issuance, refresh rotation and replay revocation, logout, password changes,
single-use password reset, inactive accounts, MFA enrollment and one-use recovery
codes. One directory test exercises two actors, separate companies, suspended or
inactive membership, denied tenant selection and transaction-scope cleanup.

Five organization tests exercise company-wide versus branch-only visibility,
independent access for a second company, denied direct reads and writes, denied
operations without permissions, permitted updates at an assigned gate, denied
branch maintenance by a branch operator, and a cross-company branch reference
rejected by a database foreign key.

Account fixtures copy the applied table definitions without data. Organization
fixtures reuse the frozen directory, role and master policy migration SQL against
temporary tables. Insert-only audit fixtures are built from model fields so the
runtime role does not need SELECT permission on persistent audit tables. Fixture
foreign keys are validated before enabling FORCE RLS on populated fixtures.

## Changes made during verification

- Database setup failures now raise a concise management-command error without
  exposing underlying connection details.
- The session integration assertion now matches the documented profile response:
  email plus both provider capability flags. Application behavior is unchanged.
- Added the reusable local verification script and five PostgreSQL branch tests.

## Remaining acceptance work

- Browser journeys: reload, concurrent expiry, account switching, slow tenant
  switches, mobile drawer operation and late responses with two synthetic accounts.
- Inspect and exercise every deployed policy and privilege in a dedicated seeded
  test database. Metadata presence and temporary policy tests do not certify every
  deployed policy expression, persistent foreign key or runtime write grant.
- Real delivery to an authorized test inbox, fresh paid onboarding and annual
  checkout remain separate checks. Test mail here stays in memory.
- Production authentication enablement, operational security review, pilot sign-off
  and deployment are still pending.

## Employee import follow-up

The approved create-only [employee import](contracts/employee-import.md) is now
implemented with duplicate codes rejected. Seven additional PostgreSQL checks
cover import validation, permissions, duplicate preservation, capacity, rollback
and its HTTP contract. The reusable verification script now runs 20 checks.

## Next implementation priority

Continue numbered step 7 with missing visitor masters, gate registration QR
references and guard assignments. Browser acceptance of CSV import remains open;
direct XLSX import is not implemented.

Gate QR and guard assignments need an approved contract. After step 7, implement
visitor registration, consent and assisted entry before induction, approvals,
passes and gate movements. Company onboarding is not visitor registration.

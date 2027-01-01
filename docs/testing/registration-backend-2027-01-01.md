# Registration backend verification — 2027-01-01

## Scope and environment

Backend API portion of Steps 7–9: masters, gate assignments/references, configurable registration/consent/private files and safety induction. Existing auth, organization, billing and role tests are included in the regression run. The frontend change recognizes security.gate and retains delegation rules.

Tests used explicit synthetic test settings and disposable PostgreSQL on a local Unix socket with TCP disabled. The test login had CREATEDB, NOSUPERUSER and NOBYPASSRLS. Django created/migrated/removed its test database. No application database migration, permission upgrade, commit or deployment was performed.

## Results

| Command | Actual result |
|---|---|
| Backend `venv/bin/python -m pytest -q` | 292 passed, 101 subtests passed in 17.08 seconds |
| Backend `venv/bin/ruff check .` | Passed |
| Backend `venv/bin/python manage.py check` with explicit test settings | No issues |
| Backend `venv/bin/python manage.py makemigrations --check --dry-run` against disposable connection | No changes detected |
| Backend `python3 scripts/check_docs.py` | Passed |
| Frontend `npm run lint` | Passed |
| Frontend `npm test` | 151 passed |
| Frontend `npm run build` | Passed |
| Frontend `npm run check:docs` | Passed |

## Evidence

| Area | Permanent coverage |
|---|---|
| Purpose/type configuration | Strict writable fields, duplicate codes/deactivation, branch visibility, foreign IDs, RLS and audit rollback |
| Guard access | Dedicated permission, current gate and branch assignment, revocation, foreign IDs, no automatic operational access |
| Gate reference | Rotation, disable, gate reassignment, inactive/unpaid denial, CSRF, response privacy, audit rollback |
| Registration | Current policy and notice, required/disabled fields, consent refusal, atomic consent evidence, unchanged retries and changed-key conflicts |
| Concurrency | Two simultaneous identical submissions create one visit |
| Assistance | Guard prerequisites, current branch access, own-host pre-registration and authenticated induction actor evidence |
| Private files | Declared MIME/signature checks, private key response, authorized attachment download, cache controls and foreign-company denial |
| Induction | Answer-key privacy, elapsed video time, acknowledgement, 80% boundary, attempt limits, request-key retry safety, obsolete content and transaction rollback |
| Contract | Published OpenAPI paths resolve to implemented HTTP methods; partial master schemas preserve PATCH semantics |
| Frontend | New guard permission is accepted and delegation still requires held permissions; existing UI regression suite passes |

The final download test initially asserted an exact Cache-Control string. The inherited never-cache decorator correctly adds stronger directives; the assertion now checks that no-store is present. No caching protection was removed.

## Limits and open work

Browser check not run: no browser automation tool was available. React screens for the new APIs are pending; backend journey tests do not certify browser/video behavior. Tests use a table-owner login with forced RLS, so the narrower runtime grants must still be checked separately during approved rollout. The new grant scripts were prepared, not applied to the application database.

Mobile OTP delivery, production approved legal/safety content, production video/private storage lifecycle, visit/storage entitlement enforcement and Steps 10–12 consumers remain pending. The completion guard exists but future approval/entry transitions have not been implemented. Full Phase 1 is not complete.

See [API contract](../contracts/visitor-registration.md), [gate contract](../contracts/gate-security.md), [runtime setup](../tenant-setup.md), and the [phase plan](../../project_docs/Phase1-Implementation-Plan.md).

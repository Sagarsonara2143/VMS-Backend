# Change checklist

Use before finishing any change. Skip lines that do not apply, but do not skip a section.

## Code

- [ ] Existing helpers reused and no duplicate logic added
- [ ] Views contain HTTP handling only, with business rules in services
- [ ] Input validated by a serializer that rejects unknown fields
- [ ] Constants and enums used instead of literal values
- [ ] Domain exceptions mapped to the right status, with no internal detail exposed

## Security and data

- [ ] Authentication and permission checked on every path, including related IDs
- [ ] Tenant work runs inside the authorized scope and filters by `tenant_id`
- [ ] Another tenant's record returns 404
- [ ] Multi-row writes and their audit event share one transaction
- [ ] Repeated and concurrent requests are safe
- [ ] No queries inside loops, and lists are paginated
- [ ] No secrets or personal data in logs, errors or responses

## Verification

- [ ] Permanent tests added or updated for the [mandatory scenarios](../testing/README.md#mandatory-scenarios)
- [ ] `python manage.py check` and `ruff check .` run and results recorded
- [ ] Relevant tests run and passing, with results recorded. Otherwise the task is not complete
- [ ] `postgres` tests run and passing if queries, tenant scope, constraints or transactions changed
- [ ] Migration command shared, not run

## Documentation

| If this changed | Update |
|---|---|
| Model, service, permission or endpoint | `docs/modules/` |
| Steps, actors or states of a process | `docs/flows/` |
| Request, response, status code, limit or throttle | `docs/contracts/` |
| Environment variable or setup step | `.env.example`, `README.md` |
| Database grant or RLS policy | `docs/tenant-setup.md` |
| Architecture or a significant trade-off | `docs/decisions/` |
| New document or module | `docs/README.md`, `docs/TASK-ROUTER.md`, the table in `AGENTS.md` |
| Phase 1 step progress | `project_docs/Phase1-Implementation-Plan.md` |
| Anything the client uses | Name the frontend follow-up work |

- [ ] Entry added to the [update log](../doc-update-log.md)
- [ ] `python scripts/check_docs.py` passes

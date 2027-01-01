# Gate security API v1

These development APIs use the [response envelope](responses.md), current membership and the existing production route gate. The organization [master contract](masters.md) still owns gate CRUD. Migration and runtime privilege instructions are in [tenant setup](../tenant-setup.md).

## Tenant routes

All paths below start with `/api/v1/tenants/{tenant_id}/`.

| Method and path | Permission and behavior |
|---|---|
| GET `gates/{gate_id}/guards/?page=1` | `organization.manage` and `roles.assign`; 25 assigned members per page |
| POST `gates/{gate_id}/guards/` | Same permissions; `{email, grant}` assigns or removes an active member idempotently |
| GET `security/gates/?page=1` | `security.gate`; returns only explicitly assigned active gates in currently assigned active branches |
| GET `gates/{gate_id}/registration/` | Scoped organization manager; `{enabled, version}` without a token |
| POST `gates/{gate_id}/registration/` | Scoped manager; empty body rotates the reference, returning `{token, version}` once |
| POST `gates/{gate_id}/registration/disable/` | Scoped manager; empty body disables the reference idempotently |

Assignments require the target's current `security.gate` permission and branch access. Self-assignment is forbidden. Reassigning a gate to another branch invalidates its previous branch snapshot. Revoking a permission or branch access takes effect on the next request. A company manager does not automatically receive operational gate access.

The new protected administrator template includes `security.gate`, so it can delegate that permission through the existing role API. Existing templates are unchanged by migration. The separately reviewed maintenance command `python manage.py enable_gate_administration --tenant-id TENANT_UUID --actor-id ADMIN_UUID` upgrades one selected protected template and writes an audit event. It verifies active administrator membership and is idempotent. It has not been run against the application database.

## Public resolution

POST `/api/v1/public/gates/resolve/` with `{token}` and the normal CSRF header. The token stays in the body and in memory. It is not a login credential. Success returns only `company_name`, `branch_name`, and `gate_name`. Invalid, rotated, disabled, inactive, reassigned or unpaid references return 404. Requests are limited to 60/minute per client IP; configure trusted proxy handling before production.

The server signs an opaque random reference and stores its digest. Rotation replaces that digest. Tokens never appear in audit rows. Management and public lookup check effective RLS; unavailable isolation returns 503. Foreign IDs return 404; insufficient permission returns 403; unknown fields return 400. Writes and their audit records share the tenant transaction and company lock.

## Verification and remaining integration

Permanent PostgreSQL tests live in `src/gate_app/tests/test_security.py`. They cover two companies, assignment prerequisites, revocation, rotation, disable, reassignment, audit rollback, CSRF and missing isolation. React understands the new permission label. The gate assignment and QR management screens are still pending; no browser integration is claimed.

# Module: role

**Code:** `src/role_app/`

## Purpose

Owns tenant roles, permission codes and assignments, and provides `authorized(...)`, the entry point for tenant business operations.

## Models

| Model | Purpose | Important constraints |
|---|---|---|
| `Role` | Named permission set in one company | Name unique per company ignoring case, one role per system key |
| `RolePermission` | One permission code on a role | Only codes from the `Permission` enum |
| `Assignment` | Gives a member a role | Once per company, user and role |
| `RoleEvent` | Append-only audit of create, grant and revoke | Runtime access is insert-only |

## Permission codes

| Code | Allows |
|---|---|
| `roles.view` | View roles |
| `roles.create` | Create custom roles |
| `roles.assign` | Grant and revoke roles |
| `organization.manage` | Manage all company locations |
| `organization.branch` | Manage employees and gates at assigned branches |

The protected `client_admin` role holds all five. `SYSTEM_ROLE_GRANTS` in `constants.py` limits what a system role can grant, even if extra rows exist.

## Services

| Function | Purpose |
|---|---|
| `access.authorized` | Open the tenant scope, verify RLS, take the write lock when needed, load permissions |
| `access.create_role`, `access.change_assignment`, `access.list_roles`, `access.effective_permissions` | Role operations |
| `provisioning.provision_client_admin` | First administrator, only inside activation |

## Endpoints

All are under `/api/v1/tenants/{tenant_id}/`. See the [roles contract](../contracts/roles.md).

| Method and path | Access |
|---|---|
| GET `permissions/` | Active member |
| GET `roles/` | `roles.view` |
| POST `roles/` | `roles.create` |
| POST `roles/{id}/grant/`, `roles/{id}/revoke/` | `roles.assign` |

## Depends on

`tenant_app` for scope and membership. `organization_app` builds on this module.

## Watch out for

- An actor can only create or assign permissions they hold. Use `require_delegable`.
- Self-assignment and self-revocation are denied. System roles cannot be changed through the API.
- Use `write=True` for changes. It takes an advisory lock per company, which also protects plan limit checks in `organization_app`.
- A new permission code needs the enum, a decision on `SYSTEM_ROLE_GRANTS`, a migration because the check constraint lists valid codes, and a plan for existing administrator roles.
- Django superusers get no tenant access from that flag.

## Tests

`src/role_app/tests/`. `test_isolation.py` needs PostgreSQL and a role without `BYPASSRLS`. `test_access.py` needs no database.

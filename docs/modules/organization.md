# Module: organization and gates

**Code:** `src/organization_app/`, `src/gate_app/`

## Purpose

Owns company master data: branches, departments, designations, employees and gates, plus branch access grants and the company dashboard. `gate_app` holds only the `Gate` model and its enums. Its API is served by `organization_app`.

## Models

All masters inherit `Master`: `tenant`, `code`, `name`, `is_active` and timestamps. Codes are unique per company and resource, ignoring case.

| Model | Extra fields |
|---|---|
| `Branch` | `kind`, `address` |
| `Department` | `branch`, fixed at creation |
| `Designation` | `grade` |
| `Employee` | `branch`, `department`, `designation`, `email`, `mobile`, `is_host`, `status` |
| `Gate` | `branch`, `kind`, `direction` |
| `BranchAccess` | Gives a member access to one branch |
| `MasterEvent` | Append-only audit of changes |

An employee is a company record, not a login account.

## Services and selectors

| Function | Purpose |
|---|---|
| `masters.master_scope` | `authorized(...)` plus an organization permission and RLS check on master tables |
| `masters.read`, `masters.save_master` | Shared read and write path for all five resources |
| `masters.import_employees` | Create employees from a parsed CSV. One company lock, one savepoint per row |
| `masters.branch_access` | Grant or revoke access to a branch |
| `masters.dashboard` | Active counts and, for the company administrator, purchased terms |
| `selectors.masters.scoped`, `selectors.masters.filtered` | Limit rows by permission and branch, then filter |

## Endpoints

All are under `/api/v1/tenants/{tenant_id}/`. See the [organization contract](../contracts/masters.md).

| Path | Methods |
|---|---|
| `branches/`, `departments/`, `designations/`, `employees/`, `gates/` | GET, POST |
| The same paths with `{id}/` | GET, PATCH, DELETE (deactivates) |
| `employees/import/` | POST. See the [import contract](../contracts/employee-import.md) |
| `branches/{id}/access/` | POST |
| `dashboard/` | GET |

## Permissions and isolation

- `organization.manage` covers the whole company.
- `organization.branch` covers employees and gates in assigned active branches. It gives read access to those branches and their departments.
- Changing branch access needs `organization.manage` and `roles.assign`. Actors cannot change their own access.
- PostgreSQL enforces the company boundary. The branch boundary is enforced only by `scoped`, so never skip it.

## Depends on

`role_app` for authorization, `tenant_app` for membership and `billing_app` for plan limits and purchased terms.

## Watch out for

- Resolve related IDs through `scoped`, as `_validate` does. Never trust `branch_id` from the request.
- An active dependent record blocks deactivation of its parent with 409.
- Creating or reactivating a branch, employee or gate checks the paid limit under the company write lock. No valid paid plan means no capacity.
- Import and single saves share `_save_in_scope`. Change validation, limits and audit there, not in one caller.
- A new master resource goes in the route list in `urls.py`. It also needs the table added in `master_scope`, a rule in `scoped`, an RLS policy and runtime grants.

## Tests

`src/organization_app/tests/`. `test_isolation.py` needs PostgreSQL and a role without `BYPASSRLS`. It also covers gates and branch scope. `test_postgres.py` covers branch policies and employee import on temporary tables. `test_masters.py` and `test_employee_import.py` need no database.

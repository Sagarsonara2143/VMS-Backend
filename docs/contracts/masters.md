# Organization settings

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

The company workspace exposes organization settings through separate navigation items. Use [tenant setup](../tenant-setup.md) and [role management](roles.md) first. These development routes remain subject to the same production gate as the directory.

## Company dashboard

`GET /api/v1/tenants/{tenant_id}/dashboard/` uses the same authenticated actor, active membership, transaction-local row security and organization permissions as the master lists. No request body or actor parameter is needed. Responses are uncached. Expect 401 for missing credentials, 403 for missing organization grants, 404 for an inaccessible company and 503 for unavailable isolation.

The response data includes the selected `tenant_id`, `is_company_admin`, `counts` and nullable `subscription`. Counts cover active branches, departments, designations, employees and gates visible in the current scope. Five count queries avoid loading employee records. Branch totals reflect assigned locations. Designations follow the master directory visibility rule.

Only the protected company administrator with organization management can receive matching paid subscription terms. The service checks the order against the current validation reference. The subscription contains `status` (active or grace), `paid_through`, `valid_until` and `terms` with name, decimal price string, currency, cycle, branch_limit, employee_limit, gate_limit, monthly_visit_limit and storage_gb. Monthly visits and storage are allowances only. Missing evidence returns null. Never infer an upcoming charge from the paid-through date.

## HTTP contract

Use Bearer authentication at `/api/v1/tenants/{tenant_id}/{resource}/`. GET returns count, next, previous and results in pages of 25. Use page, search, active and, for branch-owned records, branch_id. Leaving out active returns both active and inactive records. POST creates a record with HTTP 201. Append `{id}/` for GET, partial PATCH and DELETE. DELETE deactivates the record and returns 200 with empty data. PATCH is_active to restore it. No hard delete is exposed.

Department, employee and gate responses include read-only `branch_name` and `branch_code` alongside `branch_id` for table display. Clients submit only `branch_id`; attempts to submit read-only fields are rejected. Branch labels are loaded inside the authorized scope.

All resources accept name, code and optional is_active. Codes are unique within a company per resource, ignoring case.

| Resource | Fields beyond name, code and active flag |
|---|---|
| branches | kind (plant, office, warehouse, ho), address |
| departments | branch_id, fixed at creation |
| designations | optional grade |
| visit-purposes | optional description (500 characters); company-wide |
| employees | branch_id, department_id, designation_id, email, mobile, is_host, status (active, leave, resigned) |
| gates | branch_id, kind (main, material, contractor), direction (entry, exit, both) |

Master list responses also include `branch_capacity`. For a branches list requested with `organization.manage`, it is `{tenant_id, active_count, limit}`: the current company's total active branches and the same paid branch allowance used by saves. `limit: null` means no valid paid allowance. Counts ignore search, active filters and pagination. Other resources and branch-scoped operators receive null. This metadata does not expose prices or payment details. Clients disable Add branch while capacity is unknown, missing, or `active_count >= limit`; the backend still enforces capacity atomically on writes.

Employee lists also include `employee_capacity`: `{tenant_id, status}` with status `available`, `limit_reached` or `plan_required`. Organization managers also receive `active_count` and `limit` (null without a paid allowance). Branch-scoped operators receive only status, with no company usage totals or plan terms. Status uses the company-wide active employee count and paid employee limit, independent of filters or pagination. Other resources return null. Clients disable Add employee and CSV import while unknown or unavailable, and refresh metadata after imports/saves. Server-side write limits remain authoritative.

Gate lists include `gate_capacity` with the same status/count shape and privacy rules as `employee_capacity`, using the paid gate allowance and company-wide active gate count. Managers receive totals; branch operators receive status only. The client disables Add gate while capacity is unknown, missing or reached. Editing existing gates remains available. Other resources return null for this field.

Create a branch, department and designation before adding employees. Each department record belongs to one branch. Multiple branches can maintain separate records. Select an active department from the employee's branch. An active dependent record blocks deactivation of its parent. The employee host flag describes eligibility only and does not grant account access. [Employee CSV import](employee-import.md) creates valid rows and rejects duplicate codes without updating existing employees. Direct XLSX imports remain pending. [Guard assignments and QR references](gate-security.md) and [visitor registration](visitor-registration.md) now have backend development contracts; their React screens remain pending.

## Access rules

- organization.manage grants company-wide maintenance and is included in the initial Client Super Admin template. No automatic grants are made to existing accounts.
- organization.branch requires explicit branch access. It permits employee and gate maintenance in assigned active branches, read-only access to those branches and departments, and access to active company designations when assigned. Every lookup, including updates to related IDs, is checked server-side.
- POST `branches/{id}/access/` with member email and boolean grant. Requires both organization.manage and roles.assign. Self-grants are forbidden. Assigning a branch does not create membership or the organization.branch permission. Revoking a branch does not override company-wide grants.
- Invalid payloads return 400, missing authentication 401, denied operations 403, inaccessible IDs 404, constraints or dependency conflicts 409, and unavailable RLS 503. Master changes and access changes write audit records in the same transaction.
- PostgreSQL policies enforce tenant isolation. The application enforces branch scope. The [isolation tests](../testing/README.md#tenant-isolation-tests) cover both with two companies and two branches. Verify inactive references, role removal, stale requests and concurrent updates before release.

Company-wide active branch, employee and gate limits follow the [paid plan](billing.md). Creation and reactivation check capacity under the tenant write lock. A missing entitlement or exhausted limit returns HTTP 409 with `data.code=conflict` and a safe explanation in `data.errors.non_field_errors`: no valid paid plan, or the active record limit has been reached. These are capacity failures, not evidence of duplicate codes. Generic record conflicts mention duplicate codes (including inactive records), changed references and active dependencies.


## Local isolation evidence

The [foundation verification](../foundation-verification.md) passed five synthetic
PostgreSQL branch tests covering restricted list/detail/write access, a second
company, context cleanup and a cross-company branch foreign key. These use
connection-local fixtures and frozen policy SQL. Browser acceptance and full
verification of deployed policy expressions and write grants remain pending.

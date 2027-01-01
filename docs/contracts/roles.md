# Tenant roles and permissions

The workspace shows Roles and access for `roles.view`. The protected client administrator assignment controls subscription visibility on the [dashboard](masters.md#company-dashboard). A custom organization manager receives no billing terms.

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

[Database setup guide](../tenant-setup.md). The local development database is migrated. Other environments need the same steps.

After [company selection](tenants.md), use the current Bearer access token with the following routes under `/api/v1/tenants/{tenant_id}/`. All responses are uncached. The actor comes from the authenticated session. Each operation requires current membership in the active company, including for Django superusers.

| Method and path | Required permission | Input and result |
|---|---|---|
| GET permissions/ | Active membership | Returns tenant_id and a list of effective permission codes. No grants gives an empty list. |
| GET roles/?page=1 | roles.view | Up to 25 roles with id, name, system_key and permissions. Uses count, next, previous and results. |
| POST roles/ | roles.create | Send name and a nonempty permissions array. Returns the new custom role with 201. |
| POST roles/{role_id}/grant/ | roles.assign | Send email for an active member. Returns 200 with empty data, including on repeat. |
| POST roles/{role_id}/revoke/ | roles.assign | Send email for an active member. Returns 200 with empty data, including on repeat. |

For example, create a read-only role with this body.

```json
{"name":"Role reviewer","permissions":["roles.view"]}
```

These three actions manage roles. Each action is independent. Include roles.view for access to the React role panel. The [organization permissions](masters.md) also control branch and company settings. Department-specific grants remain pending. Unknown fields and permissions are rejected. The actor can only create, assign or revoke a subset of their effective permissions. Self-assignment and self-revocation are forbidden. A role's permission set is fixed. Remove an assignment to revoke its grants. Other assigned roles may grant the same permission.

The protected Client Super Admin template uses system key client_admin. Provisioning must explicitly create its role and organization grant rows and assign the initial administrator through a trusted operation. The [onboarding service](onboarding.md) creates the initial assignment only on authorized activation. System roles cannot be granted or revoked by these routes. Provider Admin is outside this tenant API.

Expect 400 for invalid input, 401 for expired credentials, 403 for denied actions, 404 for unavailable tenants, roles or members, 409 for duplicate role names and 503 when required database isolation is unavailable. The client never retries a write automatically. Changing tenant unmounts the previous role panel and aborts outstanding requests. Already committed changes remain effective.

## Activation and verification

- For a new environment, review the Django migrations for Role, RolePermission, Assignment and RoleEvent. Include the [policy and composite foreign key definitions](../../src/role_app/rls.py) after the tenant schema and directory policies. Model generation alone does not install these protections.
- The runtime role must not bypass RLS. Limit role and grant tables to SELECT and INSERT, assignments to SELECT, INSERT and DELETE, and role events to INSERT. Do not grant schema ownership or policy management rights. The assignment target policy permits active member lookup in the selected company for role assigners. The application accepts only exact email lookups.
- Changes use the tenant transaction and a tenant-specific advisory lock. Role creation and changed assignments insert audit records with actor, tenant, role, target where applicable, timestamp, action and request ID. Repeated unchanged assignments do not append duplicate events. Verify audit write failures roll back mutations.
- The [isolation tests](../testing/README.md#tenant-isolation-tests) cover two companies, foreign IDs and composite keys. Before release, also use a restricted PostgreSQL test role, two tenants, distinct user identities, an inactive member and an external member. Verify role lookup, forged IDs, denied direct calls, actual composite key enforcement, concurrent changes, scope cleanup and revocation. Verify the browser drops previous results during switches. Role revocation, concurrent changes and the browser check remain unverified.

## Gate operation permission

`security.gate` permits operation only at explicit current gate assignments with current branch access. Company-wide management does not substitute for this assignment. New protected administrator templates include the permission for delegation; existing templates require the explicit audited maintenance upgrade described in the [gate contract](gate-security.md). No application account was upgraded by this task.

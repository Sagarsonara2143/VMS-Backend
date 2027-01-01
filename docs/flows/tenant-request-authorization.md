# Flow: tenant request authorization

**Goal:** make sure every tenant operation is limited to one verified company and the actor's current permissions.

**Actors:** signed-in user, `role_app`, `tenant_app`, PostgreSQL.

**Contracts:** [companies](../contracts/tenants.md), [roles](../contracts/roles.md).

## Steps

1. `SessionAuthentication` identifies the user.
2. The endpoint builds `Actor(user_id, tenant_id, request_id)`. The user comes from the session and the tenant ID from the URL.
3. The service opens `authorized(actor, permission, write=...)`.
4. `tenant_context` starts a durable transaction, sets `vms.actor_id` and `vms.tenant_id` for that transaction, and checks that RLS is active.
5. It loads the company through the actor's active membership. A missing, inactive or foreign company raises `TenantAccessDeniedError`.
6. `authorized` checks RLS on the role tables. With `write=True` it also takes a per-company advisory lock.
7. Current permissions are loaded from the database. Nothing is cached in the token.
8. The service runs its queries, writes the audit event and returns evaluated results. The scope ends with the transaction.

```python
with authorized(actor, Permission.VIEW) as grants:
    rows = roles_for(actor.tenant_id)
    return rows.count(), list(rows[offset:offset + limit])
```

## Failure cases

| Case | Result |
|---|---|
| Not signed in | 401 |
| Unknown company, no membership or suspended company | 404 |
| Missing permission | 403 |
| Record belongs to another company or branch | 404 |
| RLS inactive, or the database role bypasses it | 503 |

## Checklist for a new tenant endpoint

1. Extend `RoleEndpoint` or `MasterEndpoint`, and use `self.actor(request)`.
2. Put the operation in a service that opens `authorized(...)` before any query.
3. Filter by `actor.tenant_id` and resolve every related ID through a scoped query.
4. Use `write=True` for changes and record an audit event.
5. For a new table, add a tenant foreign key, tenant-aware uniqueness, enabled and forced RLS with policies, and [runtime grants](../tenant-setup.md). Check that RLS is active on it, as `master_scope` does.
6. Test anonymous, missing permission, other company, other branch where relevant, and inactive RLS.
7. Update the module and contract documents.

## Rules to preserve

- `authorized` cannot be nested in another transaction, because `tenant_context` is durable.
- Never return a lazy queryset from the scope.
- A Django superuser needs a membership like anyone else.

## Public registration capabilities

Public registration uses a signed current gate reference, not a tenant ID supplied by the visitor. The reference digest opens a narrowly resolved transaction-local scope after paid company/gate checks. Safety operations use a stored registration receipt digest and recheck eligibility. These paths require CSRF and throttling, never grant login permissions, and are documented in the [registration flow](visitor-registration.md). Authenticated assistance still checks current membership, gate assignment and branch access.

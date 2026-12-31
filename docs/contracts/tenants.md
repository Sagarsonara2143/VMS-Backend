# Company selection and PostgreSQL isolation

React automatically selects only a single result on the sole directory page and waits for the context check. Multiple results retain manual selection. The platform administrator route skips automatic selection. See [company dashboard](masters.md#company-dashboard).

All JSON responses use the [shared response contract](responses.md). Success fields below are inside `data`.

[Database setup guide](../tenant-setup.md). The local development database is migrated. Other environments need the same steps.

Task 5 covers authenticated company discovery and selection. It grants no tenant business permissions. Use the [role contract](roles.md) for tenant authorization. See [onboarding](onboarding.md) for provider workflows. See [organization settings](masters.md) for branch permissions. An account with no active membership sees an empty directory, including a Django superuser.

## Development HTTP contract

Send the current access JWT as a Bearer credential using the [session contract](session.md). Both routes are read-only and uncached.

| GET route | Result |
|---|---|
| `/api/v1/tenants/?page=1` | A page of up to 25 active companies ordered by name and identifier. Returns count, next, previous and results. Page links are relative. |
| `/api/v1/tenants/{uuid}/context/` | The selected active company after a fresh membership check. Returns id, code and name. |

The following example shows the data object for a synthetic account.

```json
{
  "count": 1,
  "next": null,
  "previous": null,
  "results": [
    {"id": "abf20cf5-f727-4101-bced-613d0e2e1383", "code": "EXAMPLE", "name": "Example"}
  ]
}
```

Invalid pages return 400. Missing or expired credentials return 401. Inactive, inaccessible and nonexistent companies return 404 for a selection. Missing schema, unavailable database scope or inactive row security returns 503. Login and the connection probe do not prove tenant access.

React keeps a selection in memory for the signed-in page. Switching cancels the previous request and immediately removes its selection. Logout, reloading the directory and a browser reload clear selection. A context response is a point-in-time check. Future protected requests must pass the requested company to the server for fresh authorization. No tenant grants are embedded in the JWT.

## Database requirements

1. Review the Tenant and Membership model changes. Company codes are unique after trimming and lowercasing. New companies default to pending. A user has at most one membership across all companies.
2. For a new environment, review the schema and the frozen forward and reverse policy SQL from [rls.py](../../src/tenant_app/rls.py) in reviewed Django migrations. Model generation alone does not install RLS. Roll back policies only while tenant traffic is disabled.
3. Use a restricted runtime role with SELECT on the directory tables, no schema modification rights, no superuser or BYPASSRLS privilege. Keep schema ownership and provisioning separate. The directory policies alone do not permit writes. Onboarding requires the additional restricted policies and grants in its contract. The [role policies](roles.md) add a narrowly scoped membership read for assignment operations. Review all other policies before rollout.
4. Scope reads in an outer transaction using the authenticated actor UUID. Directory discovery sets an empty tenant scope and only permits the actor's own active memberships. Context lookup supplies the requested UUID and verifies membership and active status before yielding. Never reuse discovery mode for tenant business records. Those policies must deny missing tenant scope. Never return lazy querysets across the transaction boundary.
5. In an isolated PostgreSQL test database verify the policies under a restricted role, including two companies, suspended tenants, inactive memberships, failed context lookups and connection reuse. The [isolation tests](../testing/README.md#tenant-isolation-tests) cover the policies on migrated tables. Independently check runtime grants and pooled connections before release.

Only the billing-gated [onboarding service](onboarding.md) creates the initial administrator membership. Directory reads never provision access.

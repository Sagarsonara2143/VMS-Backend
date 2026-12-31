# Module: tenant

**Code:** `src/tenant_app/`

## Purpose

Owns companies, membership, registration, company lifecycle and the transaction-local tenant scope used by every other tenant module.

## Models

| Model | Purpose | Important constraints |
|---|---|---|
| `Tenant` | Company record and status | Unique code ignoring case and surrounding spaces, valid status |
| `Membership` | Links a user to a company | A user belongs to one company at most, including inactive rows |
| `CompanyApplication` | Registration details before and after activation | One application per administrator email, unique code |
| `CompanyEvent` | Append-only lifecycle history | Written in the same transaction as the change |

Statuses are `pending`, `active`, `suspended` and `closed`. No code currently moves a company to `closed`.

## Services and selectors

| Function | Purpose |
|---|---|
| `context.tenant_context` | Verify membership and open a scoped transaction |
| `context.list_tenants`, `context.has_active_membership` | Directory reads for the actor |
| `registration.request_code`, `registration.verify` | Send and check the six-digit code |
| `registration.resume_payment`, `registration.pending_application` | Reissue and resolve the signed payment link |
| `invitation.invite_company` | Provider invitation email |
| `onboarding.provision_paid` | Create the company after verified payment |
| `onboarding.decide` | Suspend or reactivate |
| `onboarding.billing_application`, `onboarding.lock_payment_application` | Authorized application access for billing |
| `selectors.tenants`, `selectors.applications` | Scoped directory and application queries |

## Endpoints

All are under `/api/v1/tenants/`.

| Method and path | Access | Contract |
|---|---|---|
| GET root, GET `{id}/context/` | Active member | [Companies](../contracts/tenants.md) |
| POST `registration/`, `registration/check-code/`, `registration/verify/`, `registration/resume/` | Public with CSRF, throttled | [Onboarding](../contracts/onboarding.md) |
| GET `time-zones/` | Public | [Onboarding](../contracts/onboarding.md#company-time-zone) |
| POST `invitations/` | `manage_companies` | [Onboarding](../contracts/onboarding.md#provider-invitation) |
| GET `applications/` | Applicant sees own, provider sees all | [Onboarding](../contracts/onboarding.md#api) |
| POST `applications/{id}/suspend/`, `applications/{id}/reactivate/` | `manage_companies` | [Onboarding](../contracts/onboarding.md#api) |

## Permissions and isolation

`permissions.can_manage_companies` allows active staff who are superusers or hold `manage_companies`. This platform permission is separate from tenant roles.

RLS policies read these transaction-local settings:

| Setting | Meaning |
|---|---|
| `vms.actor_id` | Authenticated user |
| `vms.tenant_id` | Selected company, or empty for the directory |
| `vms.onboarding` | `applicant` or `provider` |
| `vms.registration_code` | Exact code being looked up |
| `vms.payment_application` | Application locked for a verified payment |

`rls.py` holds reference SQL. The migrations hold the frozen copies that PostgreSQL actually uses.

## Depends on

`user_app` (accounts and invitations), `role_app` (first administrator role), `billing_app` (valid plan checks), `common.mail`. `role_app` and `billing_app` also call this module, so check for circular imports when adding one.

## Watch out for

- `tenant_context` uses `atomic(durable=True)` and cannot be nested in another transaction.
- Registration codes and cooldowns live in the Django cache. With the default local memory cache they are lost on restart and not shared between processes.
- A failed resend must leave the earlier code usable.
- Staff cannot activate a company by hand. Only verified payment does.
- Automatic renewal never reverses a manual suspension.

## Commands

- `check_tenant_setup` checks tables, grants and RLS under the runtime role.
- `check_local_mail` checks email delivery settings without sending.

## Tests

`src/tenant_app/tests/`. `test_postgres.py` and `test_isolation.py` need PostgreSQL and a role without `BYPASSRLS`. The others do not. `companies.py` holds the shared two-company fixture.

# Task router

Find the task, read the listed documents in order, then open the code. `AGENTS.md` is always read first. "Rules" are section numbers in [ai_coding_rules.md](../ai_coding_rules.md).

## By task

| Task | Read | Rules |
|---|---|---|
| Login, tokens, refresh, logout | [user](modules/user.md) → [sign-in flow](flows/sign-in-session.md) → [session contract](contracts/session.md) | 17, 20 |
| Password reset, MFA, account setup link | [user](modules/user.md) → [recovery contract](contracts/recovery.md) | 17, 20 |
| User model or account identity | [user](modules/user.md) → [identity decision](decisions/global-identity.md) | 11, 14, 17 |
| Company registration, verification code, invitation | [tenant](modules/tenant.md) → [onboarding flow](flows/company-onboarding.md) → [onboarding contract](contracts/onboarding.md) | 17, 23, 32 |
| Company list, selection, suspend, reactivate | [tenant](modules/tenant.md) → [companies contract](contracts/tenants.md) → [onboarding contract](contracts/onboarding.md) | 18, 19, 32 |
| Roles, permissions, assignments | [role](modules/role.md) → [authorization flow](flows/tenant-request-authorization.md) → [roles contract](contracts/roles.md) | 18, 19, 31 |
| Branches, departments, designations, employees, gates, dashboard | [organization](modules/organization.md) → [authorization flow](flows/tenant-request-authorization.md) → [organization contract](contracts/masters.md) | 7, 12, 19 |
| Gate guard assignments and registration references | [organization](modules/organization.md) → [gate security](contracts/gate-security.md) | 7, 12, 19 |
| Visitor registration, privacy notice, private uploads, safety induction | [registration](modules/registration.md) → [registration flow](flows/visitor-registration.md) → [API contract](contracts/visitor-registration.md) | 7, 12, 19, 35 |
| Employee CSV import | [organization](modules/organization.md) → [import contract](contracts/employee-import.md) | 7, 13, 19 |
| Plans, pricing, limits, subscription status | [billing](modules/billing.md) → [billing contract](contracts/billing.md) | 11, 13 |
| Checkout, webhook, settlement, renewal | [billing](modules/billing.md) → [payment flow](flows/payment-activation.md) → [Stripe contract](contracts/stripe.md) | 13, 27 |
| Response format, errors, request ID, settings | [platform](modules/platform.md) → [response contract](contracts/responses.md) | 16, 29 |
| Email content or delivery | [platform](modules/platform.md) → [local email](local-mail.md) | 25, 27 |
| Directory returns 503, RLS, database grants | [tenant setup](tenant-setup.md) → [authorization flow](flows/tenant-request-authorization.md) | 14, 19 |
| Write or fix tests | [testing guide](testing/README.md) → the module document | 35 |

## By kind of change

| Change | Also read |
|---|---|
| New tenant endpoint | [authorization flow](flows/tenant-request-authorization.md), its checklist section |
| New Django app or Phase 1 feature | [implementation plan](../project_docs/Phase1-Implementation-Plan.md) step, [module template](templates/module-template.md), Rules 4–7 |
| Model or schema change | Rules 11 and 14, the app's latest migration and its RLS definitions |
| New external service | Rules 27, and `integrations/payments` as the example |
| Background work, Redis or WebSockets | Rules 24–26. None exist yet, so this needs approval |
| Bug fix | The module document, then the existing test for that behavior. Reproduce it with a failing test first |
| Changed request or response | The contract document, then search `../VMS-Frontend/src` for consumers |

## Files to skip or ask about

[.aiignore](../.aiignore) is the full policy.

| Files | Rule |
|---|---|
| `.env` and other secrets | Never read. Use `.env.example` |
| `migrations/` | Read only for schema, RLS or migration tasks. Models show the current schema |
| `tests/` | Read when changing the behavior they cover, or writing tests |
| PDFs in `project_docs/` | Large. Read specific pages when a business rule is unclear |

If no row fits, read the closest module document and add a row here when you finish.

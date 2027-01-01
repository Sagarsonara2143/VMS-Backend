# Documentation index

Working on a task? Open the [task router](TASK-ROUTER.md). It lists the documents to read for each kind of change.

| Folder or file | Answers | Update when |
|---|---|---|
| [TASK-ROUTER.md](TASK-ROUTER.md) | What do I read for this task? | A module, flow or document is added |
| `modules/` | What does this app own and how is it built? | Models, services, permissions or endpoints change |
| `flows/` | What happens step by step across apps? | A business process changes |
| `contracts/` | What exactly does the API accept and return? | Any request, response, status code or limit changes |
| `decisions/` | Why was it built this way? | An architectural decision is made |
| [testing/](testing/README.md) | How do I test, and what must be covered? | Commands, requirements or coverage change |
| `templates/` | What format do I use? | The process changes |
| [doc-update-log.md](doc-update-log.md) | What changed, when and why? | Every code or documentation change |
| [Phase 1 plan](../project_docs/Phase1-Implementation-Plan.md) and PDFs in `project_docs/` | What does the business need? | Scope or progress changes |

Each fact has one home. Link to it instead of copying it. If a document disagrees with the code, the code is the current behavior: fix the document, or report it if the intended behavior is unclear.

## Modules

[User](modules/user.md) · [Tenant](modules/tenant.md) · [Role](modules/role.md) · [Organization and gates](modules/organization.md) · [Registration and induction](modules/registration.md) · [Billing](modules/billing.md) · [Platform](modules/platform.md)

## Flows

- [Sign-in and session](flows/sign-in-session.md)
- [Company onboarding](flows/company-onboarding.md)
- [Payment and activation](flows/payment-activation.md)
- [Tenant request authorization](flows/tenant-request-authorization.md)
- [Visitor registration and induction](flows/visitor-registration.md)

## API contracts

[Responses](contracts/responses.md) · [Session](contracts/session.md) · [Recovery and MFA](contracts/recovery.md) · [Onboarding](contracts/onboarding.md) · [Companies](contracts/tenants.md) · [Roles](contracts/roles.md) · [Organization](contracts/masters.md) · [Gate security](contracts/gate-security.md) · [Visitor registration](contracts/visitor-registration.md) · [Registration OpenAPI v1](contracts/phase1-registration-v1.openapi.json) · [Employee import](contracts/employee-import.md) · [Billing](contracts/billing.md) · [Stripe](contracts/stripe.md) · [Health](contracts/health.md)

## Setup and decisions

- [Local email](local-mail.md)
- [Database roles, RLS and 503 diagnosis](tenant-setup.md)
- [Local foundation verification](foundation-verification.md)
- [Global account identity](decisions/global-identity.md)
- [Engineering standard](../ai_coding_rules.md)

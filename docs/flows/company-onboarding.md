# Flow: company onboarding

**Goal:** turn a verified, paid registration into an active company with one administrator.

**Actors:** applicant, platform provider (optional invitation), React client, `tenant_app`, `billing_app`.

**Contracts:** [onboarding](../contracts/onboarding.md), [billing](../contracts/billing.md).

## Steps

1. Optional: a provider sends an invitation with POST `tenants/invitations/`. It reserves nothing.
2. The applicant enters company details. POST `tenants/registration/check-code/` reports whether the code is available.
3. POST `tenants/registration/` emails a six-digit code. Nothing is written to the database.
4. POST `tenants/registration/verify/` checks the code. `submit_verified` reserves an account with an unusable password and saves the `CompanyApplication`. The response holds a signed payment token.
5. The applicant chooses a plan and pays. See [payment and activation](payment-activation.md).
6. After verified payment, `provision_paid` creates the company, membership and `client_admin` role in one transaction.
7. After commit, the administrator receives a setup link. POST `auth/accept-invitation/` sets the first password.
8. The administrator signs in.

If payment is interrupted, the emailed link works for seven days. POST `tenants/registration/resume/` sends a new one.

## States

| From | Action | To |
|---|---|---|
| No company, shown as pending | Verified payment | Active |
| Active | Provider suspends | Suspended |
| Suspended | Provider reactivates with a valid plan | Active |

## Failure cases

| Case | Result |
|---|---|
| Company code already used | 409 `company_code_taken` |
| Wrong or expired code | 400. Five wrong guesses cancel the code |
| Resend too soon | 429 with `Retry-After` |
| Email delivery fails | 503, and an earlier code still works |
| Email belongs to staff, or to an account with a password or another company | 409 |
| Resume with details that do not match | Same 202 as a match |

## Rules to preserve

- Email is verified before any account is reserved.
- Only verified payment activates a company.
- One customer email belongs to one company.
- The setup link is sent only after the transaction commits.
- Public responses do not reveal accounts or pending registrations. Code availability is the only disclosure.

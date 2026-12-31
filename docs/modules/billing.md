# Module: billing

**Code:** `src/billing_app/`, `integrations/payments/`

## Purpose

Owns the plan catalog, Stripe checkout attempts, payment evidence and plan limits. Only the Stripe sandbox is supported. Live keys are rejected at startup.

## Models

| Model | Purpose | Important constraints |
|---|---|---|
| `Plan` | Pricing terms and limits | Terms never change in place. A new version needs a new code |
| `StripeCheckout` | One payment attempt for an application | One open attempt per application |
| `StripeReceipt` | Processed Stripe event IDs | Primary key prevents double processing |
| `PlanValidation` | Current proof of paid access | One per application, written only by reconciliation |
| `TrialSubscription` | Historical trials | No new trials are created |

## Services and selectors

| Function | Purpose |
|---|---|
| `catalog.create_plan`, `catalog.publish`, `catalog.list_plans` | Manage the catalog |
| `checkout.checkout`, `checkout.customer_checkout` | Staff and customer checkout through one shared path |
| `webhooks.reconcile`, `webhooks.settlement` | Verify Stripe state and record the result |
| `sandbox.sync_sandbox` | Poll Stripe events in the local development server |
| `subscriptions.manage_subscription` | Subscription status for staff |
| `selectors.plans.valid_plans`, `has_valid_plan`, `capacity`, `purchased_plan` | The only source of truth for paid access and limits |
| `selectors.catalog.offers` | Plans a pending customer can buy |

`integrations/payments/stripe_gateway.py` is the only file that calls Stripe.

## Endpoints

All are under `/api/v1/billing/`.

| Method and path | Access | Contract |
|---|---|---|
| GET and POST `plans/`, POST and PATCH `plans/{id}/` | `manage_billing` | [Billing](../contracts/billing.md) |
| GET `subscriptions/{application_id}/`, POST `checkout/{application_id}/` | `manage_billing` and `manage_companies` | [Billing](../contracts/billing.md) |
| POST `offers/`, POST `checkout/` | Signed payment token with CSRF | [Billing](../contracts/billing.md) |
| GET `portal/` | Public | [Stripe](../contracts/stripe.md) |
| POST `webhooks/stripe/` | Stripe signature | [Stripe](../contracts/stripe.md) |

## Depends on

`tenant_app` for application access and provisioning. `tenant_app` and `organization_app` read `selectors.plans`.

## Watch out for

- A browser redirect proves nothing. Only `settlement`, using state fetched from Stripe, grants access.
- Fetch from Stripe outside database locks. `revision` detects a concurrent change and returns 503 so Stripe retries.
- Paid access lasts until `valid_until`, which is the paid period plus grace days. A failed renewal never extends it.
- Visit, module and storage limits are stored but not enforced yet.
- `BILLING_ENABLED` is false in test settings. Tests turn it on where needed.
- `runserver` is overridden here to start polling, only with local settings and a Stripe key.

## Tests

`src/billing_app/tests/`. `test_isolation.py` needs PostgreSQL and a role without `BYPASSRLS`. The others do not. Stripe is never called.

# Flow: payment and activation

**Goal:** grant paid access only from verified Stripe state.

**Actors:** applicant or billing staff, Stripe, `billing_app`, `tenant_app`.

**Contracts:** [billing](../contracts/billing.md), [Stripe](../contracts/stripe.md).

## Steps

1. The customer sends the signed payment token to POST `billing/offers/`. An existing reservation is returned as `reserved_plan_id`.
2. POST `billing/checkout/` locks the application and creates or reuses the open `StripeCheckout`. Staff use `billing/checkout/{application_id}/`.
3. The transaction ends. The service then creates or retrieves the Stripe session, using the order ID as the idempotency key.
4. A second transaction rechecks the order and saves the session ID. The client is sent to Stripe.
5. Stripe events arrive by local polling (`sync_sandbox`) or the signed webhook. Both call `reconcile`.
6. `reconcile` skips known events, then fetches the current session from Stripe outside any lock.
7. `settlement` compares customer, order, amount, currency, interval, invoice and payment with the stored plan.
8. In one transaction it locks the application and order, updates `PlanValidation`, activates the company on the first payment, and saves the receipt.

## Renewal and cancellation

| Stripe state | Effect |
|---|---|
| Paid renewal | Access extended to the new period end plus grace days |
| Past due or unpaid | Existing deadline kept, not extended |
| Cancelled, or otherwise no longer valid | Access revoked for the matching order |
| Session expired without a subscription | Attempt closed, so a new one can start |

## Failure cases

| Case | Result |
|---|---|
| Duplicate event | Ignored |
| Another delivery changed the order first | 503, then retried |
| Different plan while one is reserved | 409 |
| Invalid signature or live-mode event | 400 |
| Provisioning fails | Payment record and receipt roll back together, then retried |

## Rules to preserve

- Prices come from the stored plan, never from the client.
- No Stripe call while a database lock is held.
- The receipt commits with the effect it represents.
- Event metadata only locates the order. It is not proof of payment.

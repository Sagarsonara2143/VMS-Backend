# Local Stripe sandbox

On the configured development machine, add one entry to the private backend environment. Replace the blank value with a Stripe sandbox secret beginning with `sk_test_`. Keep it out of chat and frontend files.

```dotenv
STRIPE_SECRET_KEY=
```

Saving the file reloads a standard Django development server. Restart it if automatic reloading is disabled. Refresh the browser profile after the server restarts. The platform catalog works without this key. The local billing and Stripe switches from earlier instructions have been retired. Removing the key disables Stripe calls. Live keys are rejected.

## What happens automatically

With a test key, one local `python manage.py runserver` process creates or reuses a dedicated sandbox portal configuration with Stripe email login, invoices, payment method changes and cancellation at period end. It never edits other configurations. The portal address is public and cached locally for an hour. It may take a few seconds to appear.

The development server reads [Stripe events](https://docs.stripe.com/api/events/list) using the SDK every 30 seconds, starting with up to 29 days of sandbox history in pages of 25. Use a dedicated sandbox. The process reconciles orders against Stripe, records event IDs and skips duplicates. Keep the development server running during checkout. Longer outages require separate reconciliation. Other server processes and production do not start this development worker.

A webhook is optional for development. No CLI, public tunnel or endpoint signing secret is needed for polling. To additionally enable the signed endpoint, set `STRIPE_WEBHOOK_SECRET` from that endpoint's configuration. The endpoint remains closed without its own signing secret. Never substitute the API key.

## Database setup for a fresh development environment

Paid onboarding also requires the additional migrations and column grants in [billing setup](billing.md). No separate PostgreSQL user is needed. For a new installation, install the approved requirements, follow [billing setup](billing.md) and review the migration plan before deployment. Stop traffic during changes. Apply the reviewed schema through billing migration 0004 with the authorized owner. Grant checkout SELECT before applying 0005 because the tenant directory policy reads this table even without a Stripe key.

```sql
GRANT SELECT, INSERT ON billing_app_stripecheckout TO vms_runtime;
GRANT UPDATE (session_id, closed, tenant_id, revision, customer_id, subscription_id)
  ON billing_app_stripecheckout TO vms_runtime;
GRANT SELECT, INSERT ON billing_app_stripereceipt TO vms_runtime;
GRANT INSERT, UPDATE (plan_reference, validated_at, valid_until, revoked_at)
  ON billing_app_planvalidation TO vms_runtime;
```

Apply the reviewed billing migration 0005, follow the paid onboarding rollout and check `python manage.py check_tenant_setup` under the runtime account. Keep this login restricted, without ownership or BYPASSRLS. Sharing a database account means the local web process can also write payment evidence. Only trusted server reconciliation should use those grants. Reassess privilege separation before production. Rolling back the tables deletes local payment history without canceling subscriptions.

## Endpoints and trust boundaries

Use the [customer offers and Checkout flow](billing.md) after email verification. Cancellation preserves the pending application and its private resume link.

- POST `/api/v1/billing/checkout/{application_id}/` accepts only `plan_id`. Delegated staff need company and billing grants. Active staff superusers have both. The API returns `data.url` for an authorized payer. A database constraint permits one open attempt per application. Retries use the same idempotency key or retrieve the existing session. An unresolved attempt without a session can be replaced after 24 hours. The API uses a rate limit of ten requests per user per hour.
- In **Companies → Review**, select a positive-price plan and choose **Set up Stripe Checkout**. The administrator can copy the private link for the payer. Checkout uses the saved administrator email. The first charge occurs at Checkout. Rates are monthly or annual and use two decimal places. Supported sandbox currencies are INR, USD, EUR, GBP, CAD and AUD. Stripe may impose additional minimums. The service sends the price, cycle and opaque order reference from the backend.
- GET `/api/v1/billing/portal/` returns the public Stripe portal login URL or null. Stripe verifies the payer by email. Customers can open the portal after returning from Checkout or from their signed-in account. No private customer session is handed to a platform administrator.
- POST `/api/v1/billing/webhooks/stripe/` requires the original request bytes and Stripe-Signature. Configure snapshot events for `checkout.session.completed`, `checkout.session.expired`, `invoice.paid`, `invoice.payment_succeeded`, `invoice.payment_failed`, `customer.subscription.updated` and `customer.subscription.deleted`. Use a compatible SDK API version with invoice parent subscription details, invoice payments and subscription item period dates. Limit incoming bodies to 512 KiB at the proxy too.
- The handler checks signature freshness, rejects live events, retrieves the stored Checkout session from Stripe outside database locks and verifies the subscription, customer, item, interval, currency, period, invoice and paid payment intent. A browser redirect has no authority. New orders require an active subscription and full matching payment. The reconciliation service locks the application and records the payment and unique receipt atomically. A concurrent revision returns 503 for retry. Terminal cancellation cannot be undone by an old delivery. A past-due renewal keeps the original access deadline including configured grace.
- Initial verified settlement atomically provisions the company, membership and admin role with the event receipt. The password setup link is sent after commit. No approval step is required.

## Checkout retries

The pinned SDK sends card-only `allowed_payment_method_types` and disables Managed Payments for this sandbox session only. Account defaults stay unchanged. Reassess tax handling before any production rollout.

A customer can resume a staff reservation for their own pending application. The service rechecks the application, plan and order under the application lock before binding the session. Row security stays enabled and order scope ends with the transaction. Going back from Checkout leaves the session open for retry.

Keep the same payload when retrying a Stripe idempotency key. If a deployment changes parameters and Stripe rejects the key, stop issuing attempts for that order. Check Stripe for an existing session or subscription by order reference. Reconcile any match before retrying. Only retire an unbound reservation after confirming no payment or session exists. Preserve its history.

## Verification and limitations

Use the [Stripe sandbox test guide](https://docs.stripe.com/testing) for success, failure, authentication and renewal cases. Verify portal cancellation, repeated and reordered delivery, concurrent provisioning, expiration and isolation between two synthetic companies. Confirm receipt uniqueness, unchanged permissions and absence of credentials in logs. Inspect failed deliveries in Stripe and resend them after fixing configuration. Duplicate accepted event IDs do not repeat writes.

The signed replay test uses the Stripe verifier with synthetic deliveries and mocked persistence. Local polling exercises a separate delivery path. Partial payments, taxes, discounts, refunds, dispute reversal, automated reconciliation of missed webhooks and production deployment remain outside this sandbox. Disable new checkout issuance and reconcile any outstanding sessions before disabling the sandbox.

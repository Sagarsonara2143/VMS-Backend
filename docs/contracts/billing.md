# Paid subscription catalog

Company administrators read purchased terms and usage through the [company dashboard](masters.md#company-dashboard). The platform subscription endpoint remains restricted. Stripe verifies customer identity separately in the portal.

A pending reservation keeps its original plan on customer retry, including reservations initiated by staff. See [Checkout retries](stripe.md#checkout-retries) before replacing a failed reservation.

Use [Stripe sandbox](stripe.md) for recurring payments. Only confirmed payment provisions a workspace. No free trials are available. Plan revisions retain the older record for existing subscribers and already reserved checkouts.

## Database rollout

Review `python manage.py migrate --plan` under an authorized schema owner. Never migrate as the Django runtime login. Stop writes before applying the reviewed plan. For a fresh database follow [tenant setup](../tenant-setup.md) and the [Stripe grants](stripe.md). Keep historical trial tables for policy compatibility.

1. Check for duplicate groups by trimmed lowercase administrator email and by membership user ID, including inactive rows. Resolve conflicts explicitly before adding uniqueness. Do not merge or delete accounts automatically. Check for existing superuser memberships and legacy trials.
2. Review `tenant_app.0004_paid_onboarding`, `billing_app.0006_paid_onboarding` and `billing_app.0007_customer_checkout`. They enforce uniqueness, add plan terms and paid-through dates, scope applicant order access and block new trial inserts. Existing plans default to private, with 100 employees, five gates, 10 GB and three grace days. Review before publication. Existing payment evidence retains its deadline until verified renewal.
3. After separate migration approval, apply the reviewed graph and grant the following as owner, in addition to the base Stripe grants.

Use the [reviewed subscription plans grants](../../scripts/database/grants/subscription_plans.sql) with psql variable `runtime_role` set to the restricted application login. See the [optional local setup helper](../tenant-setup.md#local-billing-helper).

4. Restart Django with the restricted login. Run `python manage.py check_tenant_setup` and verify both customer and platform permissions. Publish at least one paid plan through Plans and pricing. Stop checkout before any rollback. Preserve pricing and event history. Reversing these migrations removes constraints, scope policies, grace dates and limits without cancelling any Stripe charges.

## API under `/api/v1/billing/`

All responses use the [shared envelope](responses.md). Active staff superusers have platform access. Delegated staff need manage_billing and, for company operations, manage_companies. Public checkout uses CSRF and a signed payment token scoped to one pending application. An application UUID alone grants nothing.

| Method and path | Contract |
|---|---|
| GET plans/?page=1 | Staff catalog, 20 records per page with results and has_next |
| POST plans/ | Create immutable terms |
| POST plans/{id}/ | Replace an available offer with a new code in one transaction |
| PATCH plans/{id}/ | Change only is_visible, is_available and featured |
| POST offers/ | Send payment_token and optional page. Lists eligible offers plus any reserved plan. The nullable reserved_plan_id identifies the only payable plan when set. The UI selects its billing cycle and keeps other plans available for comparison |
| POST checkout/ | Send payment_token and plan_id. Returns the hosted Stripe URL |
| POST checkout/{application_id}/ | Staff-assisted Checkout with plan_id |
| GET subscriptions/{application_id}/ | Staff subscription status, paid_through and access deadline ends_at. Trial POST is retired |

Use a distinct code for each monthly or annual offer. Provide name, code, price (0.01–999999.99), currency, cycle, branch_limit, monthly_visit_limit, employee_limit, gate_limit, storage_gb and at least one of visitors, appointments or reports in modules. Set grace_days from 0 to 30, default 3. Use is_visible for publication, is_available for new orders and featured for recommendation. Limits are positive integers. The active branch, employee and gate counts are checked under the company write lock. Visit, module and storage usage enforcement requires the corresponding product workflows.

## Access and testing

Paid access ends at the paid period end plus grace days. Failed renewals cannot extend that deadline. Explicit cancellation or revocation terminates access when effective. Manual suspensions stay suspended. Confirm restricted-role checkout, prices after replacement, duplicate events, email failure recovery, grace boundaries and cross-company denials on isolated PostgreSQL before launch.

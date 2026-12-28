"""Exercise the sandbox boundary with synthetic Stripe objects and no network access."""

from contextlib import nullcontext
from decimal import Decimal
from time import time
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from integrations.payments.stripe_gateway import checkout_url
from src.user_app.models import User

from ..exception import BillingConflict, BillingUnavailable, InvalidPaymentEvent
from ..models import Plan, StripeCheckout
from ..services import webhooks
from ..services.checkout import terms

BASE = "/api/v1/billing/"


class PaymentTests(SimpleTestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.order = StripeCheckout(
            application_id=uuid4(), session_id="cs_test_synthetic",
            plan=Plan(price=Decimal("19.99"), currency="USD", cycle="monthly")
        )
        now = int(time())
        self.session = {
            "id": self.order.session_id, "livemode": False, "mode": "subscription",
            "client_reference_id": str(self.order.pk), "status": "complete", "customer": "cus_demo",
            "subscription": {
                "metadata": {"vms_order": str(self.order.pk)}, "id": "sub_demo",
                "customer": "cus_demo", "status": "active",
                "items": {"has_more": False, "data": [{
                    "current_period_start": now - 100, "current_period_end": now + 100,
                    "quantity": 1, "price": {"currency": "usd", "unit_amount": 1999,
                    "recurring": {"interval": "month", "interval_count": 1}},
                }]},
                "latest_invoice": {
                    "customer": "cus_demo", "amount_paid": 1999, "amount_due": 1999,
                    "currency": "usd", "status": "paid", "payments": {"data": [{
                        "status": "paid", "amount_paid": 1999,
                        "payment": {"type": "payment_intent", "payment_intent": "pi_demo"},
                    }]},
                },
            },
        }

    def test_price_and_period_come_from_plan(self) -> None:
        self.assertEqual(terms(self.order.plan)["amount"], 1999)
        self.order.plan.cycle = "annual"
        self.assertEqual(terms(self.order.plan)["interval"], "year")
        self.order.plan.currency = "JPY"
        with self.assertRaises(BillingConflict):
            terms(self.order.plan)

    def test_only_matching_paid_recurring_invoice_qualifies(self) -> None:
        self.assertTrue(webhooks.settlement(self.order, self.session).paid)
        sub = self.session["subscription"]
        invoice = sub["latest_invoice"]
        for key, invalid in (("amount_paid", 1), ("currency", "eur"), ("payments", {"data": []})):
            with patch.dict(invoice, {key: invalid}):
                self.assertFalse(webhooks.settlement(self.order, self.session).paid)
        with patch.dict(sub, status="canceled"):
            state = webhooks.settlement(self.order, self.session)
            self.assertTrue(state.closed)
            self.assertFalse(state.paid)
        with patch.dict(sub, status="past_due"):
            self.assertFalse(webhooks.settlement(self.order, self.session).paid)
        with patch.dict(sub, customer="cus_other"), self.assertRaises(BillingUnavailable):
            webhooks.settlement(self.order, self.session)

    def test_wrong_application_and_live_mode_denied(self) -> None:
        for change in ({"livemode": True}, {"client_reference_id": str(uuid4())}):
            with self.assertRaises(BillingUnavailable):
                webhooks.settlement(self.order, self.session | change)

    def test_refuses_external_redirect(self) -> None:
        data = self.session | {"status": "open", "url": "https://checkout.stripe.com.example.org/"}
        with self.assertRaises(BillingUnavailable):
            checkout_url(data, str(self.order.pk))

    def test_checkout_denies_anonymous_and_untrusted_amounts(self) -> None:
        path = BASE + f"checkout/{self.order.application_id}/"
        self.assertEqual(self.client.post(path).status_code, 401)
        self.client.force_authenticate(User(email="user@example.org"))
        response = self.client.post(path, {"amount": 1, "plan_id": uuid4()}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.post(path, {"plan_id": uuid4()}, format="json").status_code, 403)

    @override_settings(STRIPE_ENABLED=True, STRIPE_WEBHOOK_SECRET=uuid4().hex)
    def test_unverified_request_cannot_trigger_reconciliation(self) -> None:
        with (
            patch("src.billing_app.views.payments.verified_event", side_effect=InvalidPaymentEvent),
            patch("src.billing_app.views.payments.reconcile") as sync,
        ):
            response = self.client.post(BASE + "webhooks/stripe/", {"test": 1}, format="json")
            self.assertEqual(response.status_code, 400)
            sync.assert_not_called()

    def test_verified_payment_provisions_only_an_unlinked_application(self) -> None:
        event = {"id": "evt_demo", "type": "checkout.session.completed",
                 "data": {"object": {"client_reference_id": str(self.order.pk)}}}
        for tenant, status, expected in ((None, "active", 1), (uuid4(), "active", 0), (None, "past_due", 0)):
            with (
                patch.object(webhooks.transaction, "atomic", return_value=nullcontext()),
                patch.object(webhooks, "_scope"),
                patch.object(webhooks, "StripeReceipt") as receipts,
                patch.object(webhooks, "StripeCheckout") as checkouts,
                patch.object(webhooks, "retrieve_session", return_value=self.session),
                patch.object(webhooks, "lock_payment_application", return_value=tenant),
                patch.object(webhooks, "_apply"),
                patch.object(webhooks, "provision_paid") as provision,
                patch.dict(self.session["subscription"], status=status),
            ):
                orders = checkouts.objects.using.return_value
                orders.select_related.return_value.filter.return_value.first.return_value = self.order
                orders.select_for_update.return_value.get.return_value = self.order
                receipts.objects.using.return_value.filter.return_value.exists.return_value = False
                webhooks.reconcile(event)
                self.assertEqual(provision.call_count, expected)
                receipts.objects.using.return_value.create.assert_called_once()

    def test_failed_renewal_never_extends_or_revokes_grace(self) -> None:
        self.session["subscription"]["status"] = "past_due"
        state = webhooks.settlement(self.order, self.session)
        with patch.object(webhooks, "PlanValidation") as evidence, patch.object(self.order, "save"):
            webhooks._apply(self.order, state, uuid4())
            records = evidence.objects.using.return_value
            records.update_or_create.assert_not_called()
            records.filter.return_value.filter.assert_not_called()

    def test_duplicate_invoice_does_not_call_stripe(self) -> None:
        event = {"id": "evt_demo", "type": "invoice.paid", "data": {"object": {
            "parent": {"subscription_details": {"metadata": {"vms_order": str(self.order.pk)}}}
        }}}
        self.assertEqual(webhooks.order_reference(event), self.order.pk)
        with (
            patch.object(webhooks.transaction, "atomic", return_value=nullcontext()),
            patch.object(webhooks, "_scope"),
            patch.object(webhooks, "StripeReceipt") as receipts,
            patch.object(webhooks, "StripeCheckout"),
            patch.object(webhooks, "retrieve_session") as retrieve,
        ):
            receipts.objects.using.return_value.filter.return_value.exists.return_value = True
            webhooks.reconcile(event)
            retrieve.assert_not_called()

    def test_cancellation_revokes_only_matching_order(self) -> None:
        self.session["subscription"]["status"] = "canceled"
        state = webhooks.settlement(self.order, self.session)
        with patch.object(webhooks, "PlanValidation") as evidence, patch.object(self.order, "save"):
            webhooks._apply(self.order, state, None)
            rows = evidence.objects.using.return_value.filter.return_value
            rows.filter.assert_called_once_with(plan_reference="stripe:" + str(self.order.pk), revoked_at=None)
            rows.filter.return_value.update.assert_called_once()

    def test_order_id_is_the_provider_idempotency_key(self) -> None:
        from unittest.mock import MagicMock

        from integrations.payments import stripe_gateway

        sdk = MagicMock()
        client = sdk.StripeClient.return_value
        with patch.dict("sys.modules", stripe=sdk), self.settings(STRIPE_SECRET_KEY=uuid4().hex):
            stripe_gateway.checkout_session(
                order=str(self.order.pk), name="Example", **terms(self.order.plan)
            )
        request = client.v1.checkout.sessions.create.call_args
        self.assertEqual(request.kwargs["options"]["idempotency_key"], "vms-checkout-" + str(self.order.pk))
        self.assertEqual(request.args[0]["mode"], "subscription")
        self.assertEqual(request.args[0]["line_items"][0]["price_data"]["unit_amount"], 1999)

    def test_signature_verification_receives_raw_bytes_and_rejects_live_events(self) -> None:
        import json
        from unittest.mock import MagicMock

        from integrations.payments import stripe_gateway

        sdk = MagicMock()
        sdk.SignatureVerificationError = ValueError
        body = json.dumps({"id": "evt_demo", "livemode": True, "data": {"object": {}}}).encode()
        header = f"t={int(time())},v1=synthetic"
        with patch.dict("sys.modules", stripe=sdk), self.settings(STRIPE_WEBHOOK_SECRET=uuid4().hex):
            with self.assertRaises(InvalidPaymentEvent):
                stripe_gateway.verified_event(body, header)
        self.assertIs(sdk.Webhook.construct_event.call_args.args[0], body)

    def test_settled_order_links_tenant_and_sets_evidence(self) -> None:
        state = webhooks.settlement(self.order, self.session)
        tenant = uuid4()
        with patch.object(webhooks, "PlanValidation") as evidence, patch.object(self.order, "save"):
            webhooks._apply(self.order, state, tenant)
            args = evidence.objects.using.return_value.update_or_create.call_args.kwargs
            self.assertEqual(args["application_id"], self.order.application_id)
            self.assertEqual(args["defaults"]["paid_through"], state.end)
            self.assertEqual((args["defaults"]["valid_until"] - state.end).days, 3)
            self.assertEqual(self.order.tenant_id, tenant)
            self.assertIsNone(args["defaults"]["revoked_at"])


class SandboxSetupTests(SimpleTestCase):
    def test_single_key_enables_sandbox_without_other_settings(self) -> None:
        from config.settings.payments import payment_settings
        from django.core.exceptions import ImproperlyConfigured

        env = {"STRIPE_SECRET_KEY": "sk_test_" + uuid4().hex}
        settings = payment_settings(env, production=False, billing=True)
        self.assertTrue(settings["STRIPE_ENABLED"])
        self.assertEqual(settings["STRIPE_WEBHOOK_SECRET"], "")
        self.assertFalse(payment_settings({}, production=False, billing=True)["STRIPE_ENABLED"])
        with self.assertRaises(ImproperlyConfigured):
            payment_settings(env, production=True, billing=True)
        with self.assertRaises(ImproperlyConfigured):
            payment_settings({"STRIPE_SECRET_KEY": "sk_live_" + uuid4().hex}, production=False, billing=True)

    @override_settings(STRIPE_ENABLED=True, STRIPE_WEBHOOK_SECRET="")
    def test_no_webhook_without_its_own_signature_secret(self) -> None:
        with patch("src.billing_app.views.payments.verified_event") as verify:
            result = APIClient().post(BASE + "webhooks/stripe/", {}, format="json")
            self.assertEqual(result.status_code, 404)
            verify.assert_not_called()

    def test_pull_delivery_only_processes_sandbox_events(self) -> None:
        from ..services import sandbox

        events = [{"livemode": True, "id": "ignored"}, {"livemode": False, "id": "demo"}]
        with (
            patch.object(sandbox, "event_page", return_value={"data": events, "has_more": True}),
            patch.object(sandbox, "reconcile") as sync,
        ):
            self.assertEqual(sandbox.sync_page(100, None), "demo")
            sync.assert_called_once_with(events[1])

    def test_portal_reuses_dedicated_configuration(self) -> None:
        from integrations.payments import stripe_gateway

        url = "https://billing.stripe.com/p/login/test_example"
        with patch.object(stripe_gateway, "_client") as client:
            api = client.return_value.v1.billing_portal.configurations
            api.list.return_value.to_dict.return_value = {"data": [{
                "metadata": {"vms": "local-portal-v1"}, "livemode": False,
                "login_page": {"url": url},
            }]}
            self.assertEqual(stripe_gateway.portal_login(), url)
            api.create.assert_not_called()

    def test_portal_creation_is_idempotent_and_has_no_price_switching(self) -> None:
        from integrations.payments import stripe_gateway

        with patch.object(stripe_gateway, "_client") as client:
            api = client.return_value.v1.billing_portal.configurations
            api.list.return_value.to_dict.return_value = {"data": [], "has_more": False}
            api.create.return_value.to_dict.return_value = {
                "livemode": False, "login_page": {"url": "https://billing.stripe.com/p/login/test_demo"},
            }
            stripe_gateway.portal_login()
            self.assertIn("idempotency_key", api.create.call_args.kwargs["options"])
            self.assertNotIn("subscription_update", api.create.call_args.args[0]["features"])

"""Database-free API and subscription boundary tests."""

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from src.tenant_app.models import CompanyApplication
from src.user_app.models import User

from ..models import Plan, PlanValidation, TrialSubscription
from ..permissions import can_manage_billing
from ..selectors import plans
from ..selectors.subscription import subscription
from ..serializers.catalog import PlanInput, PlanOutput

BASE = "/api/v1/billing/"


@override_settings(BILLING_ENABLED=True)
class BillingTests(SimpleTestCase):
    def setUp(self) -> None:
        self.actor = User(email="staff@example.org", is_staff=True, is_superuser=True)
        self.app = CompanyApplication()
        self.plan = Plan(code="starter", trial_days=14)
        self.client = APIClient()
        self.client.force_authenticate(self.actor)
        self.url = BASE + f"subscriptions/{self.app.pk}/"
        self.fields = {
            "name": "Starter", "code": "starter", "price": "149.90", "currency": "INR",
            "cycle": "monthly", "branch_limit": 5, "monthly_visit_limit": 2000,
            "employee_limit": 25, "gate_limit": 2, "storage_gb": 10, "modules": ["visitors", "reports"],
        }

    def test_superuser_has_platform_access_and_staff_needs_grant(self) -> None:
        self.assertTrue(can_manage_billing(self.actor))
        self.actor.is_superuser = False
        with patch.object(type(self.actor.user_permissions), "filter") as grant:
            grant.return_value.exists.return_value = False
            self.assertEqual(self.client.get(BASE + "plans/").status_code, 403)
            self.assertFalse(can_manage_billing(self.actor))
            self.assertEqual(grant.call_args.kwargs["codename"], "manage_billing")

    @override_settings(BILLING_ENABLED=False)
    def test_disabled_catalog_requires_no_new_tables(self) -> None:
        self.assertFalse(can_manage_billing(self.actor))
        self.assertEqual(self.client.get(BASE + "plans/").status_code, 403)

    def test_trial_endpoint_disabled(self) -> None:
        self.assertEqual(self.client.post(self.url, {"plan_id": self.plan.pk}, format="json").status_code, 405)

    def test_customer_checkout_rejects_tampering_and_untrusted_amounts(self) -> None:
        anonymous = APIClient()
        request = {"payment_token": "invalid", "plan_id": str(self.plan.pk)}
        with self.settings(STRIPE_ENABLED=True):
            self.assertEqual(anonymous.post(BASE+"checkout/", request, format="json").status_code, 404)
            self.assertEqual(anonymous.post(BASE+"checkout/", request | {"price": 1}, format="json").status_code, 400)
            self.assertEqual(APIClient(enforce_csrf_checks=True).post(
                BASE+"checkout/", request, format="json").status_code, 403)

    def test_plan_round_trip_preserves_decimal_and_limits(self) -> None:
        form = PlanInput(data=self.fields)
        self.assertTrue(form.is_valid(), form.errors)
        output = PlanOutput(Plan(**form.validated_data)).data
        self.assertEqual(output["price"], "149.90")
        self.assertEqual(output["modules"], self.fields["modules"])
        self.assertNotIn("created_by", output)

    def test_plan_bounds(self) -> None:
        for key, value in (
            ("price", "0"), ("grace_days", 31), ("gate_limit", 0), ("price", "-0.01"), ("price", "0.001"), ("branch_limit", 0),
            ("trial_days", 91), ("cycle", "weekly"), ("code", " BAD CODE "),
            ("modules", []), ("modules", ["admin"]), ("currency", "abc"),
        ):
            self.assertFalse(PlanInput(data=self.fields | {key: value}).is_valid(), key)

    def test_expired_payment_cannot_fall_back_to_trial(self) -> None:
        with patch.object(plans, "valid_plans") as valid:
            valid.return_value.filter.return_value.exists.return_value = False
            self.assertFalse(plans.has_valid_plan(self.app.pk))

    def test_grace_period_ends_at_access_deadline(self) -> None:
        now = timezone.now()
        record = PlanValidation(validated_at=now-timedelta(days=31), paid_through=now,
                                valid_until=now+timedelta(days=3))
        with patch.object(PlanValidation.objects, "filter") as evidence, patch("django.utils.timezone.now", return_value=now):
            evidence.return_value.first.return_value = record
            self.assertEqual(subscription(self.app.pk)["status"], "grace")
            record.valid_until = now
            self.assertEqual(subscription(self.app.pk)["status"], "expired")

    def test_trial_expiry_is_exclusive(self) -> None:
        now = timezone.now()
        with (
            patch.object(PlanValidation.objects, "filter") as evidence,
            patch.object(TrialSubscription.objects, "select_related") as rows,
            patch("django.utils.timezone.now", return_value=now),
        ):
            evidence.return_value.first.return_value = None
            trial = TrialSubscription(plan=self.plan, starts_at=now - timedelta(days=1), ends_at=now)
            rows.return_value.filter.return_value.first.return_value = trial
            self.assertEqual(subscription(self.app.pk)["status"], "expired")
            trial.ends_at += timedelta(seconds=1)
            self.assertEqual(subscription(self.app.pk)["status"], "trial")

    def test_subscription_query_is_not_cacheable_or_anonymous(self) -> None:
        anonymous = APIClient()
        for url in (self.url, BASE + "plans/"):
            response = anonymous.get(url)
            self.assertEqual(response.status_code, 401)
            self.assertIn("no-store", response["Cache-Control"])

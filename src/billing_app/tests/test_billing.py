"""Database-free API and subscription boundary tests."""

from contextlib import nullcontext
from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from src.tenant_app.models import CompanyApplication
from src.user_app.models import User

from ..exception import BillingConflict
from ..models import Plan, PlanValidation, TrialSubscription
from ..permissions import can_manage_billing
from ..selectors import plans
from ..selectors.subscription import subscription
from ..serializers.catalog import PlanInput, PlanOutput
from ..services import subscriptions, trials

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
            "trial_days": 14, "modules": ["visitors", "reports"],
        }

    def test_explicit_permission_required_even_for_superuser(self) -> None:
        with patch.object(type(self.actor.user_permissions), "filter") as grant:
            grant.return_value.exists.return_value = False
            self.assertEqual(self.client.get(BASE + "plans/").status_code, 403)
            self.assertFalse(can_manage_billing(self.actor))
            self.assertEqual(grant.call_args.kwargs["codename"], "manage_billing")

    @override_settings(BILLING_ENABLED=False)
    def test_disabled_catalog_requires_no_new_tables(self) -> None:
        self.assertFalse(can_manage_billing(self.actor))
        self.assertEqual(self.client.get(BASE + "plans/").status_code, 403)

    def test_trial_rejects_client_control_of_dates_amounts_and_approval(self) -> None:
        for field in ("ends_at", "trial_days", "price", "status", "plan_valid", "created_by"):
            result = self.client.post(self.url, {"plan_id": self.plan.pk, field: 1}, format="json")
            self.assertEqual(result.status_code, 400)
            self.assertEqual(result.json()["data"]["errors"]["non_field_errors"], ["Unsupported fields."])

    def test_subscription_requires_billing_before_application_lock(self) -> None:
        with (
            patch.object(subscriptions, "billing_application", return_value=nullcontext(self.app)) as scope,
            patch("src.billing_app.services.catalog.can_manage_billing", return_value=False),
        ):
            self.assertEqual(self.client.post(self.url, {"plan_id": self.plan.pk}, format="json").status_code, 403)
            scope.assert_not_called()

    def test_plan_round_trip_preserves_decimal_and_limits(self) -> None:
        form = PlanInput(data=self.fields)
        self.assertTrue(form.is_valid(), form.errors)
        output = PlanOutput(Plan(**form.validated_data)).data
        self.assertEqual(output["price"], "149.90")
        self.assertEqual(output["modules"], self.fields["modules"])
        self.assertNotIn("created_by", output)

    def test_plan_bounds(self) -> None:
        for key, value in (
            ("price", "-0.01"), ("price", "0.001"), ("branch_limit", 0),
            ("trial_days", 91), ("cycle", "weekly"), ("code", " BAD CODE "),
            ("modules", []), ("modules", ["admin"]), ("currency", "abc"),
        ):
            self.assertFalse(PlanInput(data=self.fields | {key: value}).is_valid(), key)

    def start(self):
        return trials.start_trial(
            actor=self.actor, application=self.app, plan_id=self.plan.pk, request_id="test"
        )

    def test_one_trial_uses_server_duration_and_retries_cannot_extend(self) -> None:
        with (
            patch.object(TrialSubscription.objects, "select_related") as rows,
            patch.object(PlanValidation.objects, "filter") as evidence,
            patch.object(Plan.objects, "filter") as catalog,
            patch.object(TrialSubscription.objects, "create", side_effect=TrialSubscription) as create,
        ):
            previous = rows.return_value.filter.return_value.first
            previous.return_value = None
            evidence.return_value.exists.return_value = False
            catalog.return_value.first.return_value = self.plan
            trial, created = self.start()
            self.assertTrue(created)
            self.assertEqual(trial.ends_at - trial.starts_at, timedelta(days=14))
            previous.return_value = trial
            self.assertEqual(self.start(), (trial, False))
            self.plan = Plan(trial_days=30)
            with self.assertRaises(BillingConflict):
                self.start()
            create.assert_called_once()

    def test_no_trial_for_paid_or_activated_or_disabled_plans(self) -> None:
        with (
            patch.object(TrialSubscription.objects, "select_related") as rows,
            patch.object(PlanValidation.objects, "filter") as evidence,
            patch.object(Plan.objects, "filter") as catalog,
        ):
            rows.return_value.filter.return_value.first.return_value = None
            evidence.return_value.exists.return_value = True
            with self.assertRaises(BillingConflict):
                self.start()
            evidence.return_value.exists.return_value = False
            catalog.return_value.first.return_value = None
            with self.assertRaises(BillingConflict):
                self.start()
            self.assertEqual(catalog.call_args.kwargs["trial_days__gt"], 0)
            self.app.tenant_id = uuid4()
            with self.assertRaises(BillingConflict):
                self.start()

    def test_paid_revocation_prevents_trial_fallback(self) -> None:
        with (
            patch.object(PlanValidation.objects, "filter") as evidence,
            patch.object(plans, "valid_plans") as valid,
            patch.object(plans, "active_trials") as active,
        ):
            evidence.return_value.exists.return_value = True
            valid.return_value.filter.return_value.exists.return_value = False
            self.assertFalse(plans.has_valid_plan(self.app.pk))
            active.assert_not_called()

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

    def test_trial_response_is_uncached_and_lock_requested(self) -> None:
        data = {"status": "trial", "plan_code": "starter", "starts_at": timezone.now(),
                "ends_at": timezone.now() + timedelta(days=14)}
        with (
            patch.object(subscriptions, "require_billing"),
            patch.object(subscriptions, "billing_application", return_value=nullcontext(self.app)) as scope,
            patch.object(subscriptions, "start_trial", return_value=(None, True)),
            patch.object(subscriptions, "subscription", return_value=data),
        ):
            result = self.client.post(self.url, {"plan_id": self.plan.pk}, format="json")
            self.assertTrue(scope.call_args.kwargs["lock"])
            self.assertEqual(result.status_code, 201)
            self.assertIn("no-store", result["Cache-Control"])
            self.assertEqual(result.json()["data"]["status"], "trial")

    def test_subscription_query_is_not_cacheable_or_anonymous(self) -> None:
        anonymous = APIClient()
        for url in (self.url, BASE + "plans/"):
            response = anonymous.get(url)
            self.assertEqual(response.status_code, 401)
            self.assertIn("no-store", response["Cache-Control"])

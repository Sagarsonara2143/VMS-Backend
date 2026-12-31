"""Order isolation, settlement and paid access for real companies on PostgreSQL."""

from datetime import timedelta

from django.db import DatabaseError
from django.utils import timezone

from src.tenant_app.exception import ApplicationConflict
from src.tenant_app.models import CompanyApplication, Membership, Tenant
from src.tenant_app.services.registration import payment_token
from src.tenant_app.tests.companies import CompanyTestCase, scope

from ..exception import BillingDenied, BillingUnavailable
from ..models import PlanValidation, StripeCheckout, StripeReceipt, TrialSubscription
from ..services.checkout import customer_checkout
from ..services.subscriptions import manage_subscription
from .samples import paid_session


class BillingIsolationTests(CompanyTestCase):
    def test_no_scope_reads_nothing(self) -> None:
        self.assertFalse(StripeCheckout.objects.exists())
        self.assertFalse(TrialSubscription.objects.exists())

    def test_member_reads_only_the_own_order_and_cannot_change_it(self) -> None:
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertEqual(StripeCheckout.objects.get().pk, self.first.order_id)
            self.assertEqual(StripeCheckout.objects.update(closed=True), 0)

    def test_order_scope_exposes_one_order(self) -> None:
        with scope(stripe_order=self.first.order_id):
            self.assertEqual(StripeCheckout.objects.get().pk, self.first.order_id)
            self.assertEqual(StripeCheckout.objects.filter(pk=self.second.order_id).update(closed=True), 0)
        with self.assertRaisesMessage(DatabaseError, "row-level security"):
            with scope(stripe_order=self.first.order_id):
                StripeCheckout.objects.update(tenant_id=self.second.tenant_id)

    def test_applicant_reaches_only_the_own_pending_order(self) -> None:
        mine, other = self.apply("mine"), self.apply("other")
        order, foreign = self.order(mine, "mine"), self.order(other, "other")
        own = {"actor_id": mine.applicant_id, "onboarding": "applicant"}
        with scope(**own, payment_application=mine.pk):
            self.assertEqual(StripeCheckout.objects.get().pk, order.pk)
        with scope(**own, payment_application=other.pk):
            self.assertFalse(StripeCheckout.objects.filter(pk=foreign.pk).exists())
        for application, creator in ((other, mine.applicant), (mine, other.applicant)):
            with self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(**own, payment_application=application.pk):
                    StripeCheckout.objects.create(application=application, plan=self.plan, created_by=creator)

    def test_payment_lock_cannot_change_the_application(self) -> None:
        with self.assertRaisesMessage(DatabaseError, "row-level security"):
            with scope(payment_application=self.first.application_id):
                self.assertEqual(CompanyApplication.objects.get().pk, self.first.application_id)
                CompanyApplication.objects.update(name="Changed")

    def test_new_trials_are_blocked(self) -> None:
        application = self.apply("pending")
        now = timezone.now()
        with self.assertRaisesMessage(DatabaseError, "row-level security"):
            with scope(actor_id=self.provider.pk, onboarding="provider"):
                TrialSubscription.objects.create(
                    application=application, plan=self.plan, starts_at=now, ends_at=now + timedelta(days=7),
                    created_by=self.provider, request_id="test",
                )

    def test_expired_or_revoked_payment_blocks_only_that_company(self) -> None:
        past = timezone.now() - timedelta(minutes=1)
        evidence = PlanValidation.objects.filter(pk=self.first.application_id)
        original = evidence.values("valid_until", "revoked_at").get()
        for change in ({"valid_until": past}, {"revoked_at": past}):
            with self.subTest(change):
                evidence.update(**change)
                self.assertStatus(self.api("get", self.first.actor, "roles/"), 404)
                self.assertStatus(self.api("get", self.second.actor, "roles/"), 200)
                with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
                    self.assertFalse(Tenant.objects.exists())
                evidence.update(**original)
        self.assertStatus(self.api("get", self.first.actor, "roles/"), 200)

    def test_replayed_and_later_events_do_not_activate_twice(self) -> None:
        with scope(onboarding="provider"):
            order = StripeCheckout.objects.get(pk=self.first.order_id)
        self.settle(order, event_id="evt_first")
        self.assertEqual(StripeReceipt.objects.filter(checkout_id=order.pk).count(), 1)
        self.settle(order, event_id="evt_first_later")
        self.assertEqual(StripeReceipt.objects.filter(checkout_id=order.pk).count(), 2)
        with scope(onboarding="provider"):
            self.assertEqual(Tenant.objects.count(), 2)
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertEqual(Membership.objects.count(), 1)

    def test_unpaid_or_mismatched_session_never_activates(self) -> None:
        application = self.apply("pending")
        order = self.order(application, "pending")
        with scope(onboarding="provider"):
            other = StripeCheckout.objects.get(pk=self.first.order_id)
        with self.assertRaises(BillingUnavailable):
            self.settle(order, event_id="evt_other", session=paid_session(other))
        unpaid = paid_session(order)
        unpaid["subscription"]["latest_invoice"]["status"] = "open"
        self.settle(order, event_id="evt_unpaid", session=unpaid)
        self.assertFalse(PlanValidation.objects.filter(pk=application.pk).exists())
        with scope(onboarding="provider"):
            self.assertIsNone(CompanyApplication.objects.get(pk=application.pk).tenant_id)

    def test_paid_company_cannot_start_another_checkout(self) -> None:
        with self.assertRaises(ApplicationConflict):
            customer_checkout(
                payment_token=payment_token(CompanyApplication(pk=self.first.application_id)),
                plan_id=self.plan.pk, request_id="test",
            )

    def test_company_administrator_cannot_open_platform_billing(self) -> None:
        with self.assertRaises(BillingDenied):
            manage_subscription(
                actor=self.first.admin, application_id=self.second.application_id, request_id="test"
            )

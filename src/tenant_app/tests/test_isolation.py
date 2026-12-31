"""Onboarding and directory isolation between real companies on PostgreSQL."""

from unittest.mock import patch

from django.core import mail
from django.db import DatabaseError, connection

from src.billing_app.exception import BillingUnavailable
from src.role_app.models import Assignment, Role

from ..enums import CompanyAction, TenantStatus
from ..exception import (
    ApplicationConflict,
    CompanyCodeTaken,
    ProviderAccessDenied,
    TenantAccessDeniedError,
)
from ..models import CompanyApplication, CompanyEvent, Membership, Tenant
from ..selectors.applications import code_reserved, pending_receipt
from ..services.context import list_tenants, tenant_context
from ..services.onboarding import decide, list_applications, submit_verified
from .companies import REQUEST_ID, CompanyTestCase, application_fields, scope


class OnboardingIsolationTests(CompanyTestCase):
    def test_no_scope_reads_nothing(self) -> None:
        for model in (CompanyApplication, CompanyEvent, Tenant, Membership):
            self.assertFalse(model.objects.exists(), model.__name__)

    def test_activation_creates_one_membership_and_one_protected_role(self) -> None:
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertEqual(Membership.objects.get().user_id, self.first.admin.pk)
            self.assertEqual(Role.objects.get().system_key, "client_admin")
            self.assertEqual(Assignment.objects.get().user_id, self.first.admin.pk)
        self.assertEqual({message.to[0] for message in mail.outbox}, {self.first.admin.email, self.second.admin.email})

    def test_directory_and_context_show_only_the_own_company(self) -> None:
        count, rows = list_tenants(actor_id=self.first.admin.pk, offset=0, limit=25)
        self.assertEqual((count, [row.pk for row in rows]), (1, [self.first.tenant_id]))
        with self.assertRaises(TenantAccessDeniedError):
            with tenant_context(actor_id=self.first.admin.pk, tenant_id=self.second.tenant_id):
                self.fail("Unexpected access")
        self.assertStatus(self.api("get", self.first.actor, "context/", tenant_id=self.second.tenant_id), 404)
        self.assertStatus(self.api("get", self.first.actor, "context/"), 200)

    def test_applicant_sees_only_the_own_application(self) -> None:
        provider, count, rows, totals = list_applications(actor=self.first.admin, request_id=REQUEST_ID)
        self.assertEqual((provider, count, totals), (False, 1, None))
        self.assertEqual(rows[0].pk, self.first.application_id)
        with scope(actor_id=self.first.admin.pk, onboarding="applicant"):
            self.assertEqual(CompanyApplication.objects.get().pk, self.first.application_id)
            self.assertEqual(Tenant.objects.get().pk, self.first.tenant_id)

    def test_provider_sees_every_application(self) -> None:
        provider, count, _, _ = list_applications(actor=self.provider, request_id=REQUEST_ID)
        self.assertEqual((provider, count), (True, 2))

    def test_applicant_cannot_submit_for_another_user_or_link_a_company(self) -> None:
        other = self.second.admin
        fields = application_fields("planted")
        for changes in ({"applicant": other}, {"applicant": self.first.admin, "tenant_id": self.first.tenant_id}):
            with self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(actor_id=self.first.admin.pk, onboarding="applicant"):
                    CompanyApplication.objects.create(**fields, **changes)
        with scope(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id, onboarding="applicant"):
            self.assertEqual(CompanyApplication.objects.update(name="Changed"), 0)
            self.assertEqual(Tenant.objects.update(status=TenantStatus.CLOSED), 0)

    def test_applicant_cannot_join_or_create_a_company(self) -> None:
        user = self.apply("pending").applicant
        writes = (
            lambda: Membership.objects.create(tenant_id=self.first.tenant_id, user=user),
            lambda: Tenant.objects.create(id=self.first.tenant_id, code="planted", name="Planted"),
            lambda: CompanyEvent.objects.create(
                application_id=self.first.application_id, actor_id=user.pk,
                action=CompanyAction.ACTIVATE, request_id=REQUEST_ID,
            ),
        )
        for write in writes:
            with self.assertRaisesMessage(DatabaseError, "row-level security"):
                with scope(actor_id=user.pk, tenant_id=self.first.tenant_id, onboarding="applicant"):
                    write()

    def test_lifecycle_events_are_insert_only(self) -> None:
        with scope(actor_id=self.provider.pk, onboarding="provider"):
            self.assertFalse(CompanyEvent.objects.exists())
            self.assertEqual(CompanyEvent.objects.update(reason="Changed"), 0)
            self.assertEqual(CompanyEvent.objects.all()._raw_delete("default"), 0)

    def test_provider_scope_changes_only_the_selected_company(self) -> None:
        with scope(actor_id=self.provider.pk, tenant_id=self.first.tenant_id, onboarding="provider"):
            self.assertEqual(Tenant.objects.filter(pk=self.second.tenant_id).update(name="Taken"), 0)
            self.assertEqual(Tenant.objects.filter(pk=self.first.tenant_id).update(name="Renamed"), 1)

    def test_suspension_is_provider_only_and_blocks_one_company(self) -> None:
        change = {"application_id": self.first.application_id, "reason": "Test", "request_id": REQUEST_ID}
        with self.assertRaises(ProviderAccessDenied):
            decide(actor=self.second.admin, action=CompanyAction.SUSPEND, **change)
        decide(actor=self.provider, action=CompanyAction.SUSPEND, **change)
        self.assertStatus(self.api("get", self.first.actor, "roles/"), 404)
        self.assertStatus(self.api("get", self.second.actor, "roles/"), 200)
        decide(actor=self.provider, action=CompanyAction.REACTIVATE, **change)
        self.assertStatus(self.api("get", self.first.actor, "roles/"), 200)

    def test_code_lookup_reveals_only_the_exact_code(self) -> None:
        self.assertTrue(code_reserved("first"))
        self.assertFalse(code_reserved("firs"))
        with scope(registration_code="first"):
            self.assertEqual(CompanyApplication.objects.get().pk, self.first.application_id)
            self.assertEqual(Tenant.objects.get().pk, self.first.tenant_id)
        pending = self.apply("pending")
        self.assertEqual(pending_receipt("pending", pending.admin_email).pk, pending.pk)
        self.assertIsNone(pending_receipt("pending", self.first.admin.email))
        self.assertIsNone(pending_receipt("first", self.first.admin.email))

    def test_duplicate_code_and_second_company_conflict(self) -> None:
        with self.assertRaises(CompanyCodeTaken):
            submit_verified(fields={**application_fields("other"), "code": "FIRST"}, request_id=REQUEST_ID)
        with self.assertRaises(ApplicationConflict):
            submit_verified(
                fields={**application_fields("other"), "admin_email": self.first.admin.email}, request_id=REQUEST_ID
            )
        self.assertEqual(self.apply("pending").pk, self.apply("pending").pk)

    def test_failed_activation_rolls_back_everything(self) -> None:
        application = self.apply("pending")
        order = self.order(application, "pending")
        sent = len(mail.outbox)
        with patch("src.tenant_app.services.onboarding.provision_client_admin", side_effect=ApplicationConflict):
            with self.assertRaises(BillingUnavailable):
                self.settle(order, event_id="evt_pending")
        with scope(onboarding="provider"):
            self.assertIsNone(CompanyApplication.objects.get(pk=application.pk).tenant_id)
            self.assertFalse(Tenant.objects.filter(code="pending").exists())
        self.assertEqual(len(mail.outbox), sent)
        self.settle(order, event_id="evt_pending")
        with scope(onboarding="provider"):
            self.assertIsNotNone(CompanyApplication.objects.get(pk=application.pk).tenant_id)

    def test_scope_ends_with_the_transaction(self) -> None:
        with tenant_context(actor_id=self.first.admin.pk, tenant_id=self.first.tenant_id):
            self.assertTrue(Tenant.objects.exists())
        with connection.cursor() as cursor:
            cursor.execute("SELECT current_setting('vms.actor_id', true), current_setting('vms.tenant_id', true)")
            self.assertFalse(any(cursor.fetchone()))

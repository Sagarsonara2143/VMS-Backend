"""Database-free tests of the onboarding contract and its authorization gates."""

from contextlib import nullcontext
from secrets import token_urlsafe
from time import time
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import SimpleTestCase, override_settings
from rest_framework.test import APIClient

from src.user_app.models import User
from src.user_app.services.invitations import _send, invitation_token

from ..enums import CompanyAction, TenantStatus
from ..exception import ApplicationConflict, ProviderAccessDenied
from ..models import CompanyApplication, Tenant
from ..permissions import can_manage_companies
from ..services import onboarding

BASE = "/api/v1/tenants/applications/"
SERVICE = "src.tenant_app.services.onboarding."


class OnboardingTests(SimpleTestCase):
    def setUp(self) -> None:
        self.reserved = self.enterContext(patch("src.tenant_app.services.registration.code_reserved", return_value=False))
        self.client = APIClient()
        self.actor = User(email="actor@example.org")
        self.client.force_authenticate(self.actor)
        self.fields = {
            "name": "Example", "legal_name": "Example Company", "code": "EXAMPLE",
            "industry": "Manufacturing", "address": "1 Test Street", "city": "Example",
            "state": "State", "postcode": "00001", "country": "India",
            "contact_name": "Applicant", "contact_email": "contact@example.org",
            "contact_phone": "1234567890", "admin_email": self.actor.email,
            "timezone": "Asia/Kolkata", "date_format": "YYYY-MM-DD",
        }
        self.app = CompanyApplication(applicant=self.actor, **self.fields)

    def test_authenticated_registration_cannot_skip_verification(self) -> None:
        self.assertEqual(self.client.post(BASE, self.fields, format="json").status_code, 405)
        self.assertEqual(APIClient().get(BASE).status_code, 401)

    def test_platform_access_requires_active_staff(self) -> None:
        self.actor.is_superuser = True
        self.assertFalse(can_manage_companies(self.actor))
        self.actor.is_staff = True
        self.assertTrue(can_manage_companies(self.actor))
        self.actor.is_active = False
        self.assertFalse(can_manage_companies(self.actor))

    def test_pending_reservation_is_reused_only_for_same_company(self) -> None:
        self.actor.set_unusable_password()
        with (
            patch(SERVICE + "_transaction", return_value=nullcontext()),
            patch(SERVICE + "reserve_applicant", return_value=self.actor),
            patch(SERVICE + "_set_scope"),
            patch(SERVICE + "Membership.objects.filter") as membership,
            patch(SERVICE + "CompanyApplication.objects.filter") as rows,
        ):
            membership.return_value.exists.return_value = False
            rows.return_value.first.return_value = self.app
            self.assertIs(onboarding.submit_verified(fields=self.fields, request_id="test"), self.app)
            with self.assertRaises(ApplicationConflict):
                onboarding.submit_verified(fields=self.fields | {"code": "other"}, request_id="test")
            self.actor.is_superuser = True
            with self.assertRaises(ApplicationConflict):
                onboarding.submit_verified(fields=self.fields, request_id="test")

    def test_only_provider_gets_contact_and_plan(self) -> None:
        self.app.plan_valid = False
        for provider in (False, True):
            with patch(SERVICE + "list_applications", return_value=(provider, 1, [self.app], {"pending": 1})):
                data = self.client.get(BASE).json()["data"]
                self.assertEqual("totals" in data, provider)
                row = data["results"][0]
                self.assertEqual("admin_email" in row, provider)
                self.assertEqual("plan_valid" in row, provider)

    def test_provider_pages_use_twenty_rows_and_preserve_sort(self) -> None:
        with (
            patch(SERVICE + "_onboarding", return_value=nullcontext(True)),
            patch(SERVICE + "applications", return_value=(21, [], {"active": 21})) as listing,
        ):
            first = self.client.get(BASE, {"sort": "name"}).json()["data"]
            self.assertEqual(first["page_size"], 20)
            self.assertIn("sort=name", first["next"])
            self.assertEqual(listing.call_args.kwargs["limit"], 20)
            self.assertEqual(listing.call_args.kwargs["sort"], "name")
            second = self.client.get(first["next"]).json()["data"]
            self.assertEqual(listing.call_args.kwargs["offset"], 20)
            self.assertIsNone(second["next"])
            self.assertIn("page=1", second["previous"])
            self.assertEqual(self.client.get(BASE, {"sort": "invalid"}).status_code, 400)

    def test_status_filter_is_validated_and_preserved_in_links(self) -> None:
        with patch(SERVICE + "list_applications", return_value=(False, 100, [], None)) as listing:
            self.assertEqual(self.client.get(BASE, {"status": "other"}).status_code, 400)
            listing.assert_not_called()
            data = self.client.get(BASE, {"status": "pending", "search": "abc"}).json()["data"]
            self.assertIn("status=pending", data["next"])
            self.assertIn("search=abc", data["next"])
            self.assertEqual(listing.call_args.kwargs["status"], "pending")

    def test_profile_exposes_only_server_checked_provider_capability(self) -> None:
        with patch("src.user_app.views.session.can_manage_companies", return_value=True) as grant:
            response = self.client.get("/api/v1/auth/me/")
            self.assertIs(response.json()["data"]["can_manage_companies"], True)
            grant.assert_called_once_with(self.actor)

    def test_invalid_plan_stops_all_provisioning(self) -> None:
        with (
            patch(SERVICE + "has_valid_plan", return_value=False),
            patch(SERVICE + "invite_or_get") as invite,
        ):
            with self.assertRaises(ApplicationConflict):
                onboarding._activate(self.app, self.actor, "test")
            invite.assert_not_called()
            self.assertIsNone(self.app.tenant_id)

    def test_activation_retry_never_reactivates_suspension(self) -> None:
        self.app.tenant = Tenant(status=TenantStatus.SUSPENDED)
        with (
            patch(SERVICE + "_onboarding", return_value=nullcontext(True)),
            patch(SERVICE + "_scope"),
            patch.object(CompanyApplication.objects, "select_for_update") as apps,
            patch.object(Tenant.objects, "select_for_update") as tenants,
            patch(SERVICE + "has_valid_plan", return_value=False),
            patch(SERVICE + "_activate") as activate,
        ):
            apps.return_value.filter.return_value.first.return_value = self.app
            tenants.return_value.get.return_value = self.app.tenant
            args = dict(actor=self.actor, application_id=self.app.pk, request_id="test", reason="test")
            with self.assertRaises(ApplicationConflict):
                onboarding.decide(action=CompanyAction.ACTIVATE, **args)
            self.assertEqual(self.app.tenant.status, TenantStatus.SUSPENDED)
            activate.assert_not_called()
            with self.assertRaises(ApplicationConflict):
                onboarding.decide(action=CompanyAction.REACTIVATE, **args)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_setup_link_uses_separate_expiring_proof(self) -> None:
        self.actor.set_unusable_password()
        _send(self.actor)
        self.assertIn("/#invite?", mail.outbox[0].body)
        self.assertTrue(mail.outbox[0].body_contains("Set up my account"))
        self.assertTrue(mail.outbox[0].body_contains("30 minutes"))
        token = invitation_token.make_token(self.actor)
        self.assertFalse(default_token_generator.check_token(self.actor, token))
        self.assertTrue(invitation_token.check_token(self.actor, token))
        self.actor.set_password(token_urlsafe())
        self.assertFalse(invitation_token.check_token(self.actor, token))

    def test_accept_requires_csrf(self) -> None:
        response = APIClient(enforce_csrf_checks=True).post(
            "/api/v1/auth/accept-invitation/", {"uid": str(uuid4())}, format="json"
        )
        self.assertEqual(response.status_code, 403)

    def test_manual_activation_is_unavailable(self) -> None:
        response = self.client.post(
            BASE + f"{self.app.pk}/activate/",
            {"reason": "Reviewed", "plan_valid": True}, format="json",
        )
        self.assertEqual(response.status_code, 404)

    def test_valid_plan_provisions_once_on_retry(self) -> None:
        tenant = Tenant(status=TenantStatus.ACTIVE)
        with (
            patch(SERVICE + "_set_scope"),
            patch(SERVICE + "_scope"),
            patch.object(CompanyApplication.objects, "select_related") as apps,
            patch.object(CompanyApplication, "save"),
            patch.object(Tenant.objects, "create", return_value=tenant) as create,
            patch(SERVICE + "has_valid_plan", return_value=True),
            patch(SERVICE + "invite_or_get", return_value=self.actor) as invite,
            patch(SERVICE + "link_trial") as trial,
            patch(SERVICE + "link_checkout") as checkout,
            patch(SERVICE + "Membership.objects.create") as member,
            patch(SERVICE + "provision_client_admin") as grant,
            patch(SERVICE + "CompanyEvent.objects.create") as audit,
        ):
            apps.return_value.get.return_value = self.app
            order = uuid4()
            for _ in range(2):
                onboarding.provision_paid(self.app.pk, order)
            for operation in (create, invite, member, grant, audit, trial, checkout):
                operation.assert_called_once()
            self.assertEqual(grant.call_args.kwargs["user_id"], self.actor.pk)

    def test_invite_enqueued_only_for_new_account_after_commit(self) -> None:
        from src.user_app.services import invitations

        with (
            patch.object(User.objects, "select_for_update") as users,
            patch.object(invitations.AccountInvitation.objects, "create") as record,
            patch.object(invitations.AccountInvitation.objects, "filter") as lookup,
            patch.object(invitations.transaction, "on_commit") as after_commit,
            patch.object(invitations, "_send") as send,
        ):
            users.return_value.get_or_create.return_value = (self.actor, False)
            self.actor.set_password(token_urlsafe())
            invitations.invite_or_get(self.actor.email)
            after_commit.assert_not_called()
            users.return_value.get_or_create.return_value = (self.actor, True)
            self.actor.set_unusable_password()
            lookup.return_value.exists.return_value = True
            invitations.invite_or_get(self.actor.email)
            record.assert_called_once()
            send.assert_not_called()
            after_commit.assert_called_once()
            after_commit.call_args.args[0]()
            send.assert_called_once_with(self.actor)

    def test_public_registration_requires_csrf_and_rejects_extra_fields(self) -> None:
        public = "/api/v1/tenants/registration/"
        for path in (public, public + "verify/", public + "check-code/", public + "resume/"):
            response = APIClient(enforce_csrf_checks=True).post(path, {}, format="json")
            self.assertEqual(response.status_code, 403)
        response = APIClient().post(public, self.fields | {"plan_valid": True}, format="json")
        self.assertEqual(response.status_code, 400)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_public_code_is_bound_to_fields_single_use_and_applicant_only(self) -> None:
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        public = "/api/v1/tenants/registration/"
        client = APIClient()
        response = client.post(public, self.fields, format="json")
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["data"], {
            "accepted": True, "expires_in": 600, "resend_after": 60,
        })
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(mail.outbox[0].to, [self.actor.email])
        self.assertEqual(client.post(public, self.fields, format="json").status_code, 429)
        code = mail.outbox[0].body.split()[1]
        self.assertIn(code, mail.outbox[0].alternatives[0].content)
        self.assertNotIn(code, mail.outbox[0].subject)

        def verify(fields):
            return client.post(public + "verify/", {
                "application": fields, "verification_code": code,
            }, format="json")

        self.actor.set_unusable_password()
        self.app.code = "example"
        with (
            patch(SERVICE + "Membership.objects.filter") as membership,
            patch(SERVICE + "CompanyApplication.objects.filter") as existing,
            patch(SERVICE + "_transaction", return_value=nullcontext()),
            patch(SERVICE + "reserve_applicant", return_value=self.actor) as reserve,
            patch(SERVICE + "_set_scope") as scope,
            patch(SERVICE + "CompanyApplication.objects.create", return_value=self.app) as create,
            patch(SERVICE + "CompanyEvent.objects.create") as audit,
        ):
            membership.return_value.exists.return_value = False
            existing.return_value.first.return_value = None
            for extra in ({"code": "changed"}, {"admin_email": "other@example.org"}, {"role": "admin"}):
                self.assertEqual(verify(self.fields | extra).status_code, 400)
            reserve.assert_not_called()
            result = verify(self.fields)
            self.assertEqual(result.status_code, 201)
            self.assertEqual(result.json()["data"]["status"], "pending_payment")
            from ..services.registration import payment_application_id
            self.assertEqual(payment_application_id(result.json()["data"]["payment_token"]), self.app.pk)
            self.assertEqual(verify(self.fields).status_code, 400)
            self.assertEqual(len(mail.outbox), 2)
            receipt = mail.outbox[1]
            self.assertEqual(receipt.to, [self.actor.email])
            self.assertTrue(receipt.body_contains("Company code: example"))
            self.assertTrue(receipt.body_contains("#subscribe?token="))
            self.assertNotIn(code, receipt.body)
            self.assertNotIn(code, receipt.alternatives[0].content)
            reserve.assert_called_once_with(self.actor.email)
            scope.assert_called_once_with(self.actor, provider=False)
            create.assert_called_once()
            audit.assert_called_once()

    def test_public_delivery_failure_allows_retry_and_hides_details(self) -> None:
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        with patch("common.mail.send_mail", side_effect=OSError("private")):
            for _ in range(2):
                response = APIClient().post("/api/v1/tenants/registration/", self.fields, format="json")
                self.assertEqual(response.status_code, 503)
                self.assertNotIn("private", response.content.decode())

    def test_resend_waits_for_an_active_company(self) -> None:
        from src.user_app.services import invitations

        with (
            patch.object(invitations.AccountInvitation.objects, "filter") as lookup,
            patch.object(invitations, "has_active_membership") as member,
            patch.object(invitations, "_send") as send,
        ):
            lookup.return_value.exists.return_value = True
            member.return_value = False
            invitations.resend_if_pending(self.actor)
            send.assert_not_called()
            member.return_value = True
            invitations.resend_if_pending(self.actor)
            send.assert_called_once_with(self.actor)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_expired_registration_code_cannot_create_an_applicant(self) -> None:
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        public = "/api/v1/tenants/registration/"
        client = APIClient()
        with patch("src.tenant_app.services.registration.REGISTRATION_TTL", 0):
            client.post(public, self.fields, format="json")
        result = client.post(public + "verify/", {
            "application": self.fields, "verification_code": mail.outbox[0].body.split()[1],
        }, format="json")
        self.assertEqual(result.status_code, 400)

    def test_public_time_zone_choices_match_registration_validation(self) -> None:
        from ..serializers.application import ApplicationInput

        client = APIClient()
        response = client.get("/api/v1/tenants/time-zones/")
        self.assertEqual(response.status_code, 200)
        zones = response.json()["data"]["timezones"]
        self.assertEqual(zones, sorted(set(zones)))
        for zone in ("Asia/Kolkata", "UTC", "America/New_York"):
            self.assertIn(zone, zones)
            self.assertTrue(ApplicationInput(data=self.fields | {"timezone": zone}).is_valid())
        for invalid in ("ABC", "localtime", "posixrules", "posix/UTC", ""):
            self.assertNotIn(invalid, zones)
            form = ApplicationInput(data=self.fields | {"timezone": invalid})
            self.assertFalse(form.is_valid())
            self.assertIn("timezone", form.errors)
        result = client.post("/api/v1/tenants/registration/", self.fields | {"timezone": "ABC"}, format="json")
        self.assertEqual(result.status_code, 400)
        self.assertIn("timezone", result.json()["data"]["errors"])

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_resend_reports_remaining_wait_and_replaces_only_after_delivery(self) -> None:
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        public = "/api/v1/tenants/registration/"
        client = APIClient()
        clock = "src.tenant_app.services.registration.time"

        def send():
            return client.post(public, self.fields, format="json")

        def verify(index):
            return client.post(public + "verify/", {
                "application": self.fields,
                "verification_code": mail.outbox[index].body.split()[1],
            }, format="json")

        with patch(clock, return_value=1000):
            self.assertEqual(send().status_code, 202)
        with patch(clock, return_value=1025):
            limited = send()
            self.assertEqual(limited.status_code, 429)
            self.assertEqual(limited["Retry-After"], "35")
        self.assertEqual(len(mail.outbox), 1)
        # Expire the cooldown without waiting or altering the proof TTL.
        with patch("time.time", return_value=time() + 65):
            self.assertEqual(send().status_code, 202)
        with patch("src.tenant_app.services.registration.submit_verified", return_value=self.app) as submit:
            self.assertEqual(verify(0).status_code, 400)
            submit.assert_not_called()
            self.assertEqual(verify(1).status_code, 201)
            self.assertEqual(verify(1).status_code, 400)
            submit.assert_called_once()

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_failed_resend_preserves_unexpired_code(self) -> None:
        from django.core.cache import cache

        cache.clear()
        self.addCleanup(cache.clear)
        public = "/api/v1/tenants/registration/"
        client = APIClient()
        with patch("src.tenant_app.services.registration.REGISTRATION_COOLDOWN", 0):
            self.assertEqual(client.post(public, self.fields, format="json").status_code, 202)
        with patch("common.mail.send_mail", side_effect=OSError):
            self.assertEqual(client.post(public, self.fields, format="json").status_code, 503)
        with (
            patch("src.tenant_app.services.registration.submit_verified", return_value=self.app),
            patch("common.mail.send_mail", side_effect=OSError("private")),
            self.assertLogs("common.mail", level="WARNING") as logs,
        ):
            response = client.post(public + "verify/", {
                "application": self.fields, "verification_code": mail.outbox[0].body.split()[1],
            }, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertNotIn("private", str(logs.output))

    def test_transaction_failure_preserves_unused_code(self) -> None:
        from django.core.cache import cache
        from ..services import registration
        from ..exception import IsolationUnavailableError
        cache.clear()
        self.addCleanup(cache.clear)
        with patch.object(registration, "send_notification") as send:
            registration.request_code(self.fields)
            args = dict(application=self.fields, verification_code=send.call_args.kwargs["code"], request_id="test")
            with patch.object(registration, "submit_verified", side_effect=[IsolationUnavailableError, self.app]):
                with self.assertRaises(IsolationUnavailableError):
                    registration.verify(**args)
                self.assertIs(registration.verify(**args), self.app)

    def test_code_check_normalizes_input_and_rejects_extra_fields(self) -> None:
        path = "/api/v1/tenants/registration/check-code/"
        client = APIClient()
        result = client.post(path, {"code": "  EXAMPLE  "}, format="json")
        self.assertEqual(result.json()["data"], {"available": True})
        self.assertIn("no-store", result["Cache-Control"])
        for invalid in ({"code": "a!"}, {"code": "x", "admin_email": self.actor.email}, {"code": "x" * 65}):
            self.assertEqual(client.post(path, invalid, format="json").status_code, 400)
        self.reserved.assert_called_once_with("example")

    def test_duplicate_response_is_consistent_before_mail_and_on_insert_race(self) -> None:
        from django.core.cache import cache
        from django.db import IntegrityError
        from types import SimpleNamespace

        cache.clear()
        self.addCleanup(cache.clear)
        client = APIClient()
        path = "/api/v1/tenants/registration/"
        self.reserved.return_value = True
        responses = [
            client.post(path+"check-code/", {"code": "EXAMPLE"}, format="json"),
            client.post(path, self.fields, format="json"),
        ]
        self.assertEqual(len(mail.outbox), 0)
        self.reserved.return_value = False
        self.assertEqual(client.post(path, self.fields, format="json").status_code, 202)

        def conflict(*args):
            error = Exception()
            error.diag = SimpleNamespace(constraint_name="application_code_unique")
            raise IntegrityError from error

        with (
            patch(SERVICE+"transaction.atomic", return_value=nullcontext()),
            patch(SERVICE+"reserve_applicant", side_effect=conflict),
        ):
            responses.append(client.post(path+"verify/", {
                "application": self.fields, "verification_code": mail.outbox[0].body.split()[1],
            }, format="json"))
        for response in responses:
            self.assertEqual(response.status_code, 409)
            body = response.json()
            self.assertFalse(body["success"])
            self.assertEqual(body["data"]["code"], "company_code_taken")
            self.assertEqual(body["data"]["errors"], {"code": [body["message"]]})
            self.assertTrue(body["data"]["request_id"])
            self.assertNotIn(self.actor.email, str(body))

    def test_payment_resume_does_not_disclose_a_match(self) -> None:
        from django.core.cache import cache
        from ..services import registration
        cache.clear()
        self.addCleanup(cache.clear)
        path = "/api/v1/tenants/registration/resume/"
        client = APIClient()
        with patch.object(registration, "pending_receipt", side_effect=[None, self.app]) as lookup:
            for address in ("other@example.org", self.actor.email, self.actor.email):
                response = client.post(path, {"code": "EXAMPLE", "admin_email": address}, format="json")
                self.assertEqual(response.status_code, 202)
                self.assertEqual(response.json()["data"], {"accepted": True})
            lookup.assert_called_with("example", self.actor.email)
            self.assertEqual(len(mail.outbox), 1)
            self.assertEqual(mail.outbox[0].to, [self.actor.email])

    def test_missing_lookup_policy_fails_closed(self) -> None:
        from ..selectors import applications
        from ..exception import IsolationUnavailableError
        with patch.object(applications, "connection") as db:
            cursor = db.cursor.return_value.__enter__.return_value
            for result in (("example", True, True, False), ("example", False, True, True)):
                cursor.fetchone.return_value = result
                with self.assertRaises(IsolationUnavailableError):
                    applications._lookup_scope("example")

    def test_otp_failure_budget_is_per_issued_code(self) -> None:
        from django.core.cache import cache
        from ..exception import InvalidRegistrationCode, IsolationUnavailableError
        from ..services import registration

        cache.clear()
        self.addCleanup(cache.clear)

        def verify(code):
            return registration.verify(application=self.fields, verification_code=code, request_id="test")

        with (
            patch.object(registration, "send_notification") as send,
            patch.object(registration, "REGISTRATION_COOLDOWN", 0),
            patch.object(registration, "randbelow", side_effect=[42, 42, 43]),
            patch.object(registration, "submit_verified", side_effect=[IsolationUnavailableError, self.app]),
        ):
            registration.request_code(self.fields)
            self.assertEqual(send.call_args.kwargs["code"], "000042")
            for code in ["123456"] * 5 + ["000042"]:
                with self.assertRaises(InvalidRegistrationCode):
                    verify(code)
            registration.request_code(self.fields)
            self.assertEqual(send.call_args.kwargs["code"], "000043")
            for _ in range(4):
                with self.assertRaises(InvalidRegistrationCode):
                    verify("000042")
            with self.assertRaises(IsolationUnavailableError):
                verify("000043")
            self.assertIs(verify("000043"), self.app)

    def test_otp_expired_during_increment_is_invalid(self) -> None:
        from django.core.cache import cache
        from ..exception import InvalidRegistrationCode
        from ..services import registration

        cache.clear()
        self.addCleanup(cache.clear)
        with (
            patch.object(registration, "send_notification"),
            patch.object(registration, "randbelow", return_value=42),
            patch.object(cache, "incr", side_effect=ValueError),
        ):
            registration.request_code(self.fields)
            with self.assertRaises(InvalidRegistrationCode):
                registration.verify(application=self.fields, verification_code="123456", request_id="test")

    def test_registration_code_requires_six_ascii_digits(self) -> None:
        from ..serializers.application import RegistrationVerification

        def form(value):
            return RegistrationVerification(data={"application": self.fields, "verification_code": value})

        self.assertTrue(form("000042").is_valid())
        for value in (123456, "12345", "0000000", "12345a", "abcdef123456", " 123456", "１２３４５６"):
            serializer = form(value)
            self.assertFalse(serializer.is_valid())
            self.assertIn("verification_code", serializer.errors)

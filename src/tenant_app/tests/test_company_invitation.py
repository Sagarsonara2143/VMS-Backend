"""Provider invitation contract, audit and throttle checks without external mail."""

from unittest.mock import patch
from uuid import uuid4

from django.core.cache import cache
from django.test import SimpleTestCase
from rest_framework.test import APIClient

from src.user_app.models import User

URL = "/api/v1/tenants/invitations/"
SERVICE = "src.tenant_app.services.invitation"


class InvitationTests(SimpleTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.addCleanup(cache.clear)
        self.code_check = self.enterContext(patch(
            "src.tenant_app.serializers.invitation.code_reserved", return_value=False,
        ))
        self.send = self.enterContext(patch(SERVICE + ".send_notification", return_value=True))
        self.client = APIClient()
        self.actor = User(id=uuid4(), is_staff=True, is_superuser=True)
        self.client.force_authenticate(self.actor)

    def request(self, **changes):
        fields = {"name": "Acme", "code": "ACME", "admin_email": "ADMIN@example.com"}
        return self.client.post(URL, fields | changes, format="json")

    def test_denies_non_provider(self) -> None:
        self.actor.is_staff = False
        self.assertEqual(self.request().status_code, 403)
        self.send.assert_not_called()
        self.code_check.assert_not_called()

    def test_delivery_and_cooldown(self) -> None:
        with self.assertLogs(SERVICE, level="INFO") as logs:
            with patch(SERVICE + ".time", return_value=1000):
                self.assertEqual(self.request().status_code, 202)
            with patch(SERVICE + ".time", return_value=1025):
                response = self.request(admin_email="admin@example.com")
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response["Retry-After"], "35")
        self.assertIn(str(self.actor.pk), logs.output[0])
        self.assertNotIn("admin@example.com", str(logs.output))
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.kwargs["recipient"], "admin@example.com")
        self.assertIn("code acme", self.send.call_args.kwargs["introduction"])

    def test_actor_throttle_across_recipients(self) -> None:
        for index in range(20):
            self.assertEqual(self.request(admin_email=f"person{index}@example.org").status_code, 202)
        self.assertEqual(self.request().status_code, 429)
        self.assertEqual(self.send.call_count, 20)
        self.client.force_authenticate(User(is_staff=True, is_superuser=True))
        self.assertEqual(self.request().status_code, 202)

    def test_delivery_failure_can_retry(self) -> None:
        self.send.side_effect = [False, True]
        self.assertEqual(self.request().status_code, 503)
        self.assertEqual(self.request().status_code, 202)

    def test_rejects_invalid_fields(self) -> None:
        response = self.request(name=" ", code="Bad Code", admin_email="invalid")
        self.assertEqual(set(response.json()["data"]["errors"]), {"name", "code", "admin_email"})
        self.assertEqual(self.request(role="admin").status_code, 400)
        self.send.assert_not_called()

    def test_rejects_existing_code(self) -> None:
        self.code_check.return_value = True
        self.assertIn("code", self.request().json()["data"]["errors"])
        self.code_check.assert_called_once_with("acme")
        self.send.assert_not_called()

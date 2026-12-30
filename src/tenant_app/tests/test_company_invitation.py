from types import SimpleNamespace
from unittest.mock import patch
from django.test import SimpleTestCase
from django.core.cache import cache
from rest_framework.test import APIRequestFactory, force_authenticate
from src.tenant_app.views.invitation import InvitationView

class InvitationTests(SimpleTestCase):
    def setUp(self):
        checker = patch("src.tenant_app.serializers.invitation.code_reserved", return_value=False)
        self.code_check = checker.start()
        self.addCleanup(checker.stop)
        cache.clear()
        self.factory = APIRequestFactory()

    def request(self):
        request = self.factory.post("/", {"name": "Acme", "code": "acme", "admin_email": "admin@example.com"}, format="json")
        force_authenticate(request, user=SimpleNamespace(is_authenticated=True))
        return InvitationView.as_view()(request)

    @patch("src.tenant_app.views.invitation.can_manage_companies", return_value=False)
    def test_denies_non_provider(self, permission):
        self.assertEqual(self.request().status_code, 403)

    @patch("src.tenant_app.views.invitation.can_manage_companies", return_value=True)
    @patch("src.tenant_app.views.invitation.send_notification", return_value=True)
    def test_delivery_and_cooldown(self, send, permission):
        self.assertEqual(self.request().status_code, 202)
        self.assertEqual(send.call_args.kwargs["recipient"], "admin@example.com")
        self.assertEqual(self.request().status_code, 429)
        send.assert_called_once()

    @patch("src.tenant_app.views.invitation.can_manage_companies", return_value=True)
    @patch("src.tenant_app.views.invitation.send_notification", return_value=False)
    def test_delivery_failure_can_retry(self, send, permission):
        self.assertEqual(self.request().status_code, 503)
        self.assertEqual(self.request().status_code, 503)


    def test_serializer_rejects_invalid_fields(self):
        from src.tenant_app.views.invitation import InvitationInput
        form = InvitationInput(data={"name": " ", "code": "Bad Code", "admin_email": "invalid"})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"name", "code", "admin_email"})

    def test_serializer_rejects_existing_code(self):
        from src.tenant_app.views.invitation import InvitationInput
        self.code_check.return_value = True
        form = InvitationInput(data={"name": "Acme", "code": "acme", "admin_email": "ADMIN@example.com"})
        self.assertFalse(form.is_valid())
        self.assertIn("code", form.errors)

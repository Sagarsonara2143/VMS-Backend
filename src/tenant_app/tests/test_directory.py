"""Directory API and fail-closed boundary tests without provisioning a database."""

from contextlib import nullcontext
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from src.user_app.models import User

from ..exception import IsolationUnavailableError, TenantAccessDeniedError
from ..models import Tenant
from ..services.context import _scope

VIEW = "src.tenant_app.views.tenant."
URL = "/api/v1/tenants/"


class DirectoryTests(SimpleTestCase):
    def setUp(self) -> None:
        self.client = APIClient()
        self.actor = User(email="member@example.org")
        self.tenant = Tenant(name="Company", code="COMP")
        self.detail = f"{URL}{self.tenant.pk}/context/"

    def test_anonymous_access_denied(self) -> None:
        for url in (URL, self.detail):
            self.assertEqual(self.client.get(url).status_code, 401)

    def test_authenticated_actor_only_and_bounded_pagination(self) -> None:
        self.client.force_authenticate(user=self.actor)
        with patch(VIEW + "list_tenants", return_value=(51, [self.tenant])) as read:
            response = self.client.get(URL, {"user": uuid4(), "page": 2, "page_size": 500})
        read.assert_called_once_with(actor_id=self.actor.pk, offset=25, limit=25)
        self.assertEqual(response.status_code, 200)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(response.json()["data"]["next"], URL + "?page=3")
        self.assertEqual(response.json()["data"]["previous"], URL + "?page=1")
        self.assertEqual(set(response.json()["data"]["results"][0]), {"id", "code", "name"})

    def test_invalid_page_rejected(self) -> None:
        self.client.force_authenticate(user=self.actor)
        self.assertEqual(self.client.get(URL, {"page": 0}).status_code, 400)

    def test_active_context_uses_authenticated_actor(self) -> None:
        self.client.force_authenticate(user=self.actor)
        with patch(VIEW + "tenant_context", return_value=nullcontext(self.tenant)) as scope:
            response = self.client.get(self.detail)
        scope.assert_called_once_with(actor_id=self.actor.pk, tenant_id=self.tenant.pk)
        self.assertEqual(response.json()["data"]["id"], str(self.tenant.pk))

    def test_invisible_company_does_not_disclose_ownership(self) -> None:
        self.actor.is_superuser = True
        self.client.force_authenticate(user=self.actor)
        with patch(VIEW + "tenant_context", side_effect=TenantAccessDeniedError):
            response = self.client.get(self.detail)
        self.assertEqual(response.status_code, 404)
        self.assertNotIn(str(self.tenant.pk), response.content.decode())

    def test_rls_required_for_both_tables(self) -> None:
        with patch("src.tenant_app.services.context.connection") as db:
            cursor = db.cursor.return_value.__enter__.return_value
            for result in ((False, True), (True, False), (None, None)):
                cursor.fetchone.return_value = result
                with self.assertRaises(IsolationUnavailableError):
                    _scope(self.actor.pk)
            cursor.fetchone.return_value = (True, True)
            _scope(self.actor.pk, self.tenant.pk)
            self.assertEqual(cursor.execute.call_args.args[1], [str(self.actor.pk), str(self.tenant.pk)])

    def test_missing_isolation_returns_service_unavailable(self) -> None:
        self.client.force_authenticate(user=self.actor)
        with patch(VIEW + "list_tenants", side_effect=IsolationUnavailableError):
            self.assertEqual(self.client.get(URL).status_code, 503)

    def test_directory_read_only(self) -> None:
        self.client.force_authenticate(user=self.actor)
        self.assertEqual(self.client.post(URL, {}).status_code, 405)

"""Exercise JWT issuance and expiry with synthetic sessions and no database."""

from contextlib import nullcontext
from datetime import timedelta
from secrets import token_urlsafe
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase
from django.utils import timezone
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken

from ..constants import REFRESH_COOKIE, REFRESH_PATH
from ..models import LoginSession, User
from ..services import session


class ContractTests(SimpleTestCase):
    def setUp(self) -> None:
        cache.clear()
        self.addCleanup(cache.clear)
        self.client = APIClient()
        self.user = User(email="test@example.org")
        self.user.set_unusable_password()

    def post(self, route: str, body: dict):
        return self.client.post(REFRESH_PATH + route + "/", body, format="json")

    def test_invalid_fields_and_json_use_safe_errors(self) -> None:
        for body in ({"email": "bad", "password": ""}, {"is_staff": True}):
            response = self.post("login", body)
            self.assertEqual(response.status_code, 400)
            result = response.json()
            self.assertFalse(result["success"])
            self.assertEqual(result["data"]["code"], "validation_error")
            self.assertEqual(result["data"]["request_id"], response["X-Request-ID"])
            self.assertEqual(set(result["data"]["errors"]),
                             {"email", "password"} if "email" in body else {"non_field_errors"})
        response = self.client.generic("POST", REFRESH_PATH + "login/", b"{", "application/json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json()["data"]["code"], "invalid_json")

    def test_session_lifetimes_rotation_and_cookie(self) -> None:
        with patch.object(LoginSession, "save", autospec=True) as save:
            pair = session._start(self.user, mfa_verified=False)
            row = save.call_args.args[0]
        with patch.object(session, "login", return_value=pair):
            result = self.post("login", {"email": self.user.email, "password": token_urlsafe()})
        data = result.json()["data"]
        self.assertEqual(set(data), {"access", "refresh"})
        self.assertTrue(result.cookies[REFRESH_COOKIE]["httponly"])
        self.assertIn("no-store", result["Cache-Control"])
        self.assertTrue(data["refresh"] == result.cookies[REFRESH_COOKIE].value)
        access = AccessToken(data["access"])
        refresh = RefreshToken(data["refresh"])
        self.assertEqual(access["exp"] - access["iat"], 900)
        self.assertAlmostEqual(refresh["exp"] - refresh["iat"], 604800, delta=1)
        access.set_exp(lifetime=-timedelta(seconds=1))
        denied = self.client.get(REFRESH_PATH + "me/", HTTP_AUTHORIZATION=f"Bearer {access}")
        self.assertEqual(denied.status_code, 401)
        self.assertFalse(denied.json()["success"])
        self.assertEqual(denied.json()["data"]["code"], "unauthorized")
        row.expires_at = timezone.now() + timedelta(minutes=2)
        with (
            patch.object(session.transaction, "atomic", return_value=nullcontext()),
            patch.object(LoginSession.objects, "select_for_update") as locked,
            patch.object(LoginSession, "save"),
        ):
            locked.return_value.select_related.return_value.get.return_value = row
            rotated = self.post("refresh", {}).json()["data"]
            self.assertFalse(rotated["refresh"] == data["refresh"])
            self.assertEqual(RefreshToken(rotated["refresh"])["exp"], int(row.expires_at.timestamp()))
            self.assertEqual(AccessToken(rotated["access"])["exp"], int(row.expires_at.timestamp()))
            with patch.object(LoginSession.objects, "select_related") as sessions:
                sessions.return_value.get.return_value = row
                profile = self.client.get(
                    REFRESH_PATH + "me/", HTTP_AUTHORIZATION="Bearer " + rotated["access"]
                )
            self.assertEqual(profile.status_code, 200)
            self.assertEqual(profile.json()["data"], {
                "email": self.user.email, "can_manage_companies": False, "can_manage_billing": False,
            })
            self.client.cookies.clear()
            self.assertEqual(self.post("refresh", {"refresh": data["refresh"]}).status_code, 401)
            self.assertIsNotNone(row.revoked_at)

    def test_expired_refresh_and_logout(self) -> None:
        token = RefreshToken.for_user(self.user)
        token.set_exp(lifetime=-timedelta(seconds=1))
        self.assertEqual(self.post("refresh", {"refresh": str(token)}).status_code, 401)
        result = self.post("logout", {})
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.json()["data"], {})
        self.assertTrue(result.json()["success"])

    def test_refresh_with_explicit_token_needs_csrf_and_rejects_mismatch(self) -> None:
        client = APIClient(enforce_csrf_checks=True)
        path = REFRESH_PATH + "refresh/"
        body = {"refresh": token_urlsafe()}
        denied = client.post(path, body, format="json")
        self.assertEqual(denied.status_code, 403)
        self.assertEqual(denied.json()["data"]["code"], "forbidden")
        csrf = client.get(REFRESH_PATH + "csrf/").json()["data"]["csrf"]
        pair = session.Credentials(token_urlsafe(), token_urlsafe(), 600)
        with patch.object(session, "rotate", return_value=pair) as rotate:
            response = client.post(path, body, format="json", HTTP_X_CSRFTOKEN=csrf)
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.json()["data"]["refresh"] == pair.refresh)
            mismatch = client.post(path, body, format="json", HTTP_X_CSRFTOKEN=csrf)
            self.assertEqual(mismatch.status_code, 401)
            self.assertEqual(rotate.call_count, 1)

    def test_throttle_keeps_retry_header(self) -> None:
        from rest_framework.exceptions import Throttled

        with patch.object(session, "login", side_effect=Throttled(wait=20)):
            result = self.post("login", {"email": self.user.email, "password": token_urlsafe()})
        self.assertEqual(result.status_code, 429)
        self.assertEqual(result["Retry-After"], "20")
        self.assertEqual(result.json()["data"]["code"], "too_many_requests")

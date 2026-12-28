"""Database-free verification of recovery and MFA boundaries."""

from secrets import token_urlsafe
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth.tokens import default_token_generator
from django.core import mail
from django.test import Client, SimpleTestCase, override_settings

from ..constants import REFRESH_COOKIE, REFRESH_PATH
from ..exception import FactorUnavailable, SessionDenied
from ..models import Authenticator, User
from ..services import factor


class RecoveryTests(SimpleTestCase):
    """Use only synthetic identities and Django's in-memory mailbox."""

    def setUp(self) -> None:
        self.client = Client(enforce_csrf_checks=True)

    def post(self, route: str, **body: str):
        csrf = self.client.get(REFRESH_PATH + "csrf/").json()["data"]["csrf"]
        return self.client.post(
            REFRESH_PATH + route + "/", body,
            content_type="application/json", HTTP_X_CSRFTOKEN=csrf,
        )

    def test_csrf_required(self) -> None:
        for route in ("forgot-password", "reset-password", "mfa/verify"):
            self.assertEqual(self.client.post(REFRESH_PATH + route + "/").status_code, 403)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_reset_link_and_generic_response(self) -> None:
        user = User(email="person@example.org")
        user.set_password(token_urlsafe())
        with patch.object(User.objects, "filter") as lookup:
            lookup.return_value.first.side_effect = [user, None]
            known = self.post("forgot-password", email=user.email)
            unknown = self.post("forgot-password", email="unknown@example.org")
        self.assertEqual(known.status_code, 202)
        self.assertEqual(known.json()["data"], unknown.json()["data"])
        self.assertEqual(len(mail.outbox), 1)
        self.assertIn("/#reset?uid=", mail.outbox[0].body)
        self.assertNotIn("token", known.json()["data"])

    def test_challenge_never_issues_cookie(self) -> None:
        challenge = factor.Challenge(uuid4())
        with patch("src.user_app.services.session.login", return_value=challenge):
            response = self.post("login", email="person@example.org", password=token_urlsafe())
        self.assertEqual(response.status_code, 202)
        self.assertEqual(response.json()["data"], {"challenge": str(challenge.challenge)})
        self.assertNotIn(REFRESH_COOKIE, response.cookies)

    def test_disabled_tools_cannot_bypass_factor(self) -> None:
        user = User(email="person@example.org")
        with patch.object(Authenticator.objects, "filter") as lookup:
            lookup.return_value.first.return_value = Authenticator(user=user, is_enabled=True)
            with patch.object(factor, "_tools", side_effect=FactorUnavailable):
                with self.assertRaises(FactorUnavailable):
                    factor.begin(user)
                with self.assertRaises(SessionDenied):
                    factor.begin(user, enroll=True)

    def test_invalid_factor_denied(self) -> None:
        with patch("src.user_app.services.session.verify_factor", side_effect=SessionDenied):
            response = self.post("mfa/verify", challenge=str(uuid4()), code="000000")
        self.assertEqual(response.status_code, 401)
        self.assertNotIn(REFRESH_COOKIE, response.cookies)

    def test_django_token_expires_on_password_change(self) -> None:
        user = User(email="person@example.org")
        user.set_password(token_urlsafe())
        proof = default_token_generator.make_token(user)
        self.assertTrue(default_token_generator.check_token(user, proof))
        user.set_password(token_urlsafe())
        self.assertFalse(default_token_generator.check_token(user, proof))

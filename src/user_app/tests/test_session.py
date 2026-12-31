"""Session HTTP tests for an isolated PostgreSQL test database."""

from secrets import token_urlsafe

from django.test import Client, TestCase

from ..constants import REFRESH_COOKIE, REFRESH_PATH
from ..models import User


class SessionTests(TestCase):
    """Exercise actual cookie, CSRF, signature and revocation paths."""

    def setUp(self) -> None:
        self.client = Client(enforce_csrf_checks=True)
        self.password = token_urlsafe()
        self.user = User.objects.create_user("person@example.org", self.password)

    def post(self, action: str, **body: str):
        csrf = self.client.get(REFRESH_PATH + "csrf/").json()["data"]["csrf"]
        return self.client.post(
            REFRESH_PATH + action + "/", body,
            content_type="application/json", HTTP_X_CSRFTOKEN=csrf,
        )

    def login(self) -> str:
        response = self.post("login", email=self.user.email, password=self.password)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(set(response.json()["data"]), {"access", "refresh"})
        self.assertTrue(response.cookies[REFRESH_COOKIE]["httponly"])
        return response.json()["data"]["access"]

    def profile(self, access: str):
        return self.client.get(REFRESH_PATH + "me/", HTTP_AUTHORIZATION=f"Bearer {access}")

    def test_csrf_and_anonymous_denial(self) -> None:
        for action in ("login", "refresh", "logout"):
            self.assertEqual(self.client.post(REFRESH_PATH + action + "/").status_code, 403)
        self.assertEqual(self.client.get(REFRESH_PATH + "me/").status_code, 401)
        self.assertEqual(self.post("refresh").status_code, 401)

    def test_rotation_and_replay_revoke_session(self) -> None:
        access = self.login()
        self.assertEqual(self.profile(access).json()["data"], {
            "email": self.user.email,
            "can_manage_companies": False,
            "can_manage_billing": False,
        })
        old = self.client.cookies[REFRESH_COOKIE].value
        response = self.post("refresh")
        self.assertEqual(response.status_code, 200)
        self.assertNotEqual(old, self.client.cookies[REFRESH_COOKIE].value)
        self.client.cookies[REFRESH_COOKIE] = old
        self.assertEqual(self.post("refresh").status_code, 401)
        self.assertEqual(self.profile(response.json()["data"]["access"]).status_code, 401)

    def test_logout_is_idempotent(self) -> None:
        access = self.login()
        self.assertEqual(self.post("logout").status_code, 200)
        self.assertEqual(self.post("logout").status_code, 200)
        self.assertEqual(self.profile(access).status_code, 401)

    def test_password_change_invalidates_session(self) -> None:
        access = self.login()
        self.user.set_password(token_urlsafe())
        self.user.save(update_fields=["password"])
        self.assertEqual(self.profile(access).status_code, 401)
        self.assertEqual(self.post("refresh").status_code, 401)

    def test_unknown_and_inactive_accounts_have_same_response(self) -> None:
        self.user.is_active = False
        self.user.save(update_fields=["is_active"])
        for email in (self.user.email, "absent@example.org"):
            response = self.post("login", email=email, password=self.password)
            self.assertEqual(response.status_code, 401)
            self.assertEqual(response.json()["data"]["code"], "unauthorized")
            self.assertNotIn(REFRESH_COOKIE, response.cookies)

    def test_reset_ends_session_and_cannot_be_replayed(self) -> None:
        from django.contrib.auth.tokens import default_token_generator

        access = self.login()
        body = {
            "uid": str(self.user.pk),
            "token": default_token_generator.make_token(self.user),
            "new_password": token_urlsafe(),
        }
        self.assertEqual(self.post("reset-password", **body).status_code, 200)
        self.assertEqual(self.post("reset-password", **body).status_code, 400)
        self.assertEqual(self.profile(access).status_code, 401)
        self.assertEqual(self.post("refresh").status_code, 401)

    def test_enrollment_challenge_and_recovery_are_single_use(self) -> None:
        import pyotp
        from cryptography.fernet import Fernet

        credentials = {"email": self.user.email, "password": self.password}
        with self.settings(VMS_MFA_KEY=Fernet.generate_key().decode()):
            enrollment = self.post("login", **credentials, enroll=True)
            self.assertEqual(enrollment.status_code, 202)
            self.assertNotIn(REFRESH_COOKIE, enrollment.cookies)
            pending = enrollment.json()["data"]
            code = pyotp.TOTP(pending["setup_key"]).now()
            confirmed = self.post("mfa/verify", challenge=pending["challenge"], code=code)
            self.assertEqual(confirmed.status_code, 200)
            backup = confirmed.json()["data"]["recovery_codes"][0]
            self.assertEqual(
                self.post("mfa/verify", challenge=pending["challenge"], code=backup).status_code,
                401,
            )
            for expected in (200, 401):
                challenge = self.post("login", **credentials).json()["data"]
                self.assertEqual(set(challenge), {"challenge"})
                result = self.post("mfa/verify", **challenge, code=backup)
                self.assertEqual(result.status_code, expected)
                self.assertNotIn("recovery_codes", result.json()["data"])

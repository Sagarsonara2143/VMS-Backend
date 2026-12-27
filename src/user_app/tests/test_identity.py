"""Identity contract checks that require no database tables."""

from unittest.mock import patch

from django.core.exceptions import ValidationError
from django.test import SimpleTestCase

from ..models import User
from ..serializers import LoginSerializer


class IdentityTests(SimpleTestCase):
    """Check account and login behavior without issuing a session."""

    def test_login_canonicalizes_email_only(self) -> None:
        password = "  synthetic input  "
        form = LoginSerializer(data={"email": "  Person@Example.org ", "password": password})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.validated_data["email"], "person@example.org")
        self.assertEqual(form.validated_data["password"], password)
        self.assertEqual(form.data, {})

    def test_invalid_login_fields(self) -> None:
        form = LoginSerializer(data={"email": "invalid", "password": ""})
        self.assertFalse(form.is_valid())
        self.assertEqual(set(form.errors), {"email", "password"})

    def test_manager_creates_unprivileged_account(self) -> None:
        with patch.object(User, "save") as save:
            user = User.objects.create_user(" Person@Example.org ")
            save.assert_called_once()
        self.assertEqual(user.get_username(), "person@example.org")
        self.assertFalse(user.has_usable_password())
        self.assertFalse(user.is_staff)
        self.assertFalse(user.is_superuser)

    def test_invalid_email_rejected_before_write(self) -> None:
        with self.assertRaises(ValidationError):
            User.objects.create_user("invalid")

    def test_superuser_flags_required(self) -> None:
        for flag in ("is_staff", "is_superuser"):
            with self.subTest(flag=flag), self.assertRaises(ValueError):
                User.objects.create_superuser("person@example.org", **{flag: False})

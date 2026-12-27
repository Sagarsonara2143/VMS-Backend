"""Verify the probes without provisioning a test database."""

from unittest.mock import patch

from django.db import OperationalError
from django.test import SimpleTestCase, override_settings


@override_settings(ALLOWED_HOSTS=["testserver"])
class HealthTests(SimpleTestCase):
    """Check the HTTP contract without allowing database access."""

    def test_live_is_public_and_uncached(self) -> None:
        response = self.client.get("/health/live/")
        self.assertEqual(response.json(), {"status": "ok"})
        self.assertIn("no-store", response["Cache-Control"])
        self.assertNotEqual(response["X-Request-ID"], self.client.get("/health/live/")["X-Request-ID"])

    def test_ready(self) -> None:
        with patch("config.health.connection") as db:
            cursor = db.cursor.return_value.__enter__.return_value
            cursor.fetchone.return_value = (1,)
            response = self.client.get("/health/ready/")
            cursor.execute.assert_called_once_with("SELECT 1")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"status": "ok"})

    def test_database_failure_is_sanitized(self) -> None:
        with patch("config.health.connection") as db:
            db.cursor.side_effect = OperationalError("private diagnostic")
            response = self.client.get("/health/ready/")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["code"], "service_unavailable")
        self.assertEqual(response.json()["request_id"], response["X-Request-ID"])
        self.assertNotIn(b"private diagnostic", response.content)

    def test_write_rejected(self) -> None:
        self.assertEqual(self.client.post("/health/live/").status_code, 405)

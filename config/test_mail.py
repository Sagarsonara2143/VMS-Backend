"""Check SMTP configuration using only synthetic values and mocked connections."""

from io import StringIO
from secrets import token_hex
from smtplib import SMTPAuthenticationError
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured
from django.core.mail import send_mail
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase

from .settings.mail import mail_settings


class MailSettingsTests(SimpleTestCase):
    def setUp(self) -> None:
        self.environment = {
            "VMS_EMAIL_MODE": "gmail",
            "EMAIL_HOST_USER": "sender@example.org",
            "EMAIL_HOST_PASSWORD": token_hex(8),
        }

    def test_local_default_ignores_credentials(self) -> None:
        settings = mail_settings({"EMAIL_HOST_PASSWORD": token_hex(8)})
        self.assertEqual(settings["EMAIL_HOST"], "127.0.0.1")
        self.assertNotIn("EMAIL_HOST_PASSWORD", settings)

    def test_gmail_requires_valid_settings(self) -> None:
        for key, invalid in (
            ("VMS_EMAIL_MODE", "unknown"), ("EMAIL_HOST_USER", "bad"),
            ("EMAIL_HOST_PASSWORD", ""), ("EMAIL_HOST_PASSWORD", "invalid"),
        ):
            with self.assertRaises(ImproperlyConfigured) as failure:
                mail_settings(self.environment | {key: invalid})
            self.assertNotIn(self.environment["EMAIL_HOST_PASSWORD"], str(failure.exception))

    def test_smtp_uses_gmail_configuration(self) -> None:
        self.assertTrue(
            mail_settings(self.environment | {"VMS_EMAIL_MODE": "smtp"})
            == mail_settings(self.environment)
        )

    def test_console_requires_interactive_development(self) -> None:
        for production, interactive in ((True, True), (False, False)):
            with patch("sys.stdout.isatty", return_value=interactive):
                with self.assertRaises(ImproperlyConfigured):
                    mail_settings({"VMS_EMAIL_MODE": "console"}, production=production)

    def test_console_previews_body_without_smtp(self) -> None:
        with patch("sys.stdout.isatty", return_value=True):
            config = mail_settings(self.environment | {"VMS_EMAIL_MODE": "console"})
        self.assertNotIn("EMAIL_HOST_PASSWORD", config)
        with (
            self.settings(SETTINGS_MODULE="config.settings.test", **config),
            patch("sys.stdout", new_callable=StringIO) as output,
            patch("smtplib.SMTP") as smtp,
            patch("src.tenant_app.management.commands.check_local_mail.SMTP") as probe,
        ):
            call_command("check_local_mail", stdout=output)
            self.assertIn("Console preview enabled", output.getvalue())
            with self.assertRaises(CommandError):
                call_command("check_local_mail", gmail=True)
            send_mail("Preview", "Synthetic message body", None, ["user@example.org"])
            self.assertIn("Synthetic message body", output.getvalue())
            smtp.assert_not_called()
            probe.assert_not_called()

    def test_sender_and_tls(self) -> None:
        secret = self.environment["EMAIL_HOST_PASSWORD"]
        grouped = " ".join(secret[i:i + 4] for i in range(0, 16, 4))
        settings = mail_settings(self.environment | {"EMAIL_HOST_PASSWORD": grouped})
        self.assertTrue(settings["EMAIL_HOST_PASSWORD"] == secret)
        self.assertEqual(settings["DEFAULT_FROM_EMAIL"], "VMS Support <sender@example.org>")
        self.assertTrue(settings["EMAIL_USE_TLS"])
        self.assertFalse(settings["EMAIL_USE_SSL"])
        self.assertEqual(settings["EMAIL_PORT"], 587)
        self.assertEqual(settings["EMAIL_HOST"], "smtp.gmail.com")

    def test_gmail_probe_uses_tls_login_without_sending(self) -> None:
        with (
            self.settings(SETTINGS_MODULE="config.settings.test", **mail_settings(self.environment)),
            patch("smtplib.SMTP") as smtp,
        ):
            server = smtp.return_value
            server.noop.return_value = (250, b"OK")
            output = StringIO()
            call_command("check_local_mail", gmail=True, stdout=output)
            server.starttls.assert_called_once()
            server.login.assert_called_once()
            server.sendmail.assert_not_called()
            self.assertIn("No email was sent", output.getvalue())

    def test_gmail_probe_hides_auth_failure(self) -> None:
        with (
            self.settings(SETTINGS_MODULE="config.settings.test", **mail_settings(self.environment)),
            patch("smtplib.SMTP") as smtp,
        ):
            smtp.return_value.login.side_effect = SMTPAuthenticationError(535, b"private details")
            with self.assertRaises(CommandError) as failure:
                call_command("check_local_mail", gmail=True)
            smtp.return_value.login.assert_called_once()
            self.assertIn("Gmail rejected authentication", str(failure.exception))
            self.assertNotIn("private details", str(failure.exception))

    def test_multipart_alternatives_preserve_link_and_escape_html(self) -> None:
        from django.core import mail

        from common.mail import send_notification

        link = "https://example.org/#reset?uid=test&token=synthetic"
        with self.settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend"):
            self.assertTrue(send_notification(
                recipient="recipient@example.org", subject="Password reset",
                heading="Reset", introduction="Example <script>", guidance="Keep private",
                link=link, action="Reset password",
            ))
        message = mail.outbox[-1]
        self.assertEqual(message.message().get_content_type(), "multipart/alternative")
        self.assertIn(link, message.body)
        html, content_type = message.alternatives[0]
        self.assertEqual(content_type, "text/html")
        self.assertIn('href="' + link.replace("&", "&amp;") + '"', html)
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>", html)

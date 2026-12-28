"""Exercise the local mail diagnostic without connecting to a real mailbox."""

from io import StringIO
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

SMTP_CLIENT = "src.tenant_app.management.commands.check_local_mail.SMTP"


class LocalMailTests(SimpleTestCase):
    def test_probe_only_uses_noop(self) -> None:
        with patch(SMTP_CLIENT) as smtp:
            server = smtp.return_value.__enter__.return_value
            server.noop.return_value = (250, b"OK")
            output = StringIO()
            call_command("check_local_mail", stdout=output)
            server.noop.assert_called_once_with()
            server.sendmail.assert_not_called()
            self.assertIn("No email was sent", output.getvalue())

    @override_settings(SETTINGS_MODULE="config.settings.test", EMAIL_HOST="example.invalid")
    def test_remote_host_refused(self) -> None:
        with patch(SMTP_CLIENT) as smtp, self.assertRaises(CommandError):
            call_command("check_local_mail")
        smtp.assert_not_called()

    def test_connection_details_are_private(self) -> None:
        with patch(SMTP_CLIENT, side_effect=OSError("private details")):
            with self.assertRaises(CommandError) as result:
                call_command("check_local_mail")
        self.assertNotIn("private details", str(result.exception))

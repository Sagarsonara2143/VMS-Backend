"""Probe the local development SMTP listener without sending a message."""

from argparse import ArgumentParser
from smtplib import SMTP, SMTPAuthenticationError

from django.conf import settings
from django.core.mail import get_connection
from django.core.management.base import BaseCommand, CommandError

from config.settings.mail import CONSOLE_BACKEND


class Command(BaseCommand):
    help = "Check local SMTP availability without sending mail or accessing inbox contents."

    def add_arguments(self, parser: ArgumentParser) -> None:
        parser.add_argument(
            "--gmail", action="store_true",
            help="Authenticate with the configured Gmail SMTP account over STARTTLS.",
        )

    def handle(self, *args, **options) -> None:
        if settings.SETTINGS_MODULE not in {"config.settings.local", "config.settings.test"}:
            raise CommandError("Use local or test settings for this check.")
        if options["gmail"]:
            self._check_gmail()
            return
        if settings.EMAIL_BACKEND == CONSOLE_BACKEND:
            self.stdout.write("Console preview enabled. No SMTP connection or email delivery.")
            return
        if settings.EMAIL_HOST != "127.0.0.1":
            raise CommandError("For Gmail SMTP use check_local_mail --gmail.")
        try:
            with SMTP(settings.EMAIL_HOST, settings.EMAIL_PORT, timeout=settings.EMAIL_TIMEOUT) as smtp:
                status, _ = smtp.noop()
        except OSError:
            raise CommandError("Local SMTP unavailable. See docs/local-mail.md.") from None
        if status != 250:
            raise CommandError("Local SMTP did not accept the check. See docs/local-mail.md.")
        self.stdout.write("Local SMTP responded. No email was sent.")

    def _check_gmail(self) -> None:
        if not (
            settings.EMAIL_BACKEND == "django.core.mail.backends.smtp.EmailBackend"
            and settings.EMAIL_HOST == "smtp.gmail.com"
            and settings.EMAIL_PORT == 587
            and settings.EMAIL_USE_TLS
            and not settings.EMAIL_USE_SSL
            and settings.EMAIL_HOST_USER
            and settings.EMAIL_HOST_PASSWORD
        ):
            raise CommandError("Configure Gmail SMTP first. See docs/local-mail.md.")
        try:
            with get_connection() as backend:
                status, _ = backend.connection.noop()
        except SMTPAuthenticationError:
            raise CommandError("Gmail rejected authentication. Check the App Password.") from None
        except OSError:
            raise CommandError("Gmail SMTP connection failed. Check network and TLS.") from None
        if status != 250:
            raise CommandError("Gmail SMTP did not accept the check.")
        self.stdout.write("Gmail SMTP authenticated. No email was sent.")

"""Start sandbox payment sync only in the local development server process."""

from threading import Event, Thread

from django.conf import settings
from django.core.management.commands.runserver import Command as DjangoRunserver

from ...services.sandbox import sync_sandbox


class Command(DjangoRunserver):
    def inner_run(self, *args, **options):
        if settings.SETTINGS_MODULE != "config.settings.local" or not settings.STRIPE_ENABLED:
            return super().inner_run(*args, **options)
        stop = Event()
        worker = Thread(target=sync_sandbox, args=(stop,), daemon=True, name="stripe-sandbox")
        worker.start()
        try:
            return super().inner_run(*args, **options)
        finally:
            stop.set()
            worker.join(timeout=5)

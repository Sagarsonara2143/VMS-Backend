"""Development-only pull delivery for machines without a public webhook URL."""

import logging
from threading import Event
from time import time

from django.core.cache import cache
from django.db import close_old_connections, connections

from integrations.payments.stripe_gateway import event_page, portal_login

from ..constants import STRIPE_EVENT_BATCH, STRIPE_POLL_SECONDS, STRIPE_PORTAL_CACHE_KEY
from ..exception import BillingUnavailable, InvalidPaymentEvent
from .webhooks import reconcile

logger = logging.getLogger(__name__)
HISTORY_SECONDS = 29 * 86400
PORTAL_TTL = 3600


def sync_page(since: int, after: str | None) -> str | None:
    page = event_page(since=since, after=after, limit=STRIPE_EVENT_BATCH)
    events = page["data"]
    for event in events:
        if event.get("livemode") is not False:
            continue
        try:
            reconcile(event)
        except InvalidPaymentEvent:
            # Other integrations on the account can use non-UUID reference IDs.
            continue
    return events[-1]["id"] if events and page["has_more"] else None


def sync_sandbox(stop: Event) -> None:
    """Scan recent events after restart and overlap successive windows for delayed delivery."""
    since = int(time()) - HISTORY_SECONDS
    after = None
    boundary = int(time())
    while not stop.is_set():
        close_old_connections()
        try:
            if not cache.get(STRIPE_PORTAL_CACHE_KEY):
                try:
                    cache.set(STRIPE_PORTAL_CACHE_KEY, portal_login(), PORTAL_TTL)
                except BillingUnavailable:
                    logger.warning("Stripe sandbox portal unavailable. Check Stripe test settings.")
            if after is None:
                boundary = int(time())
            after = sync_page(since, after)
            if not after:
                since = boundary - 2 * STRIPE_POLL_SECONDS
        except (BillingUnavailable, KeyError, TypeError, ValueError):
            logger.warning("Stripe sandbox sync paused. Retrying without advancing the cursor.")
            stop.wait(STRIPE_POLL_SECONDS)
            continue
        finally:
            connections.close_all()
        stop.wait(1 if after else STRIPE_POLL_SECONDS)

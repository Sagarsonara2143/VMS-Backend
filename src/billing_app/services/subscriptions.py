"""Access to a single platform application under explicit provider authorization."""

import logging
from uuid import UUID

from django.conf import settings

from src.tenant_app.services.onboarding import billing_application
from src.user_app.models import User

from ..selectors.subscription import subscription
from .catalog import require_billing

logger = logging.getLogger(__name__)


def manage_subscription(
    *, actor: User, application_id: UUID, request_id: str
) -> dict:
    require_billing(actor)
    with billing_application(actor=actor, application_id=application_id, lock=False) as application:
        result = subscription(application.pk)
    logger.info("Subscription review actor=%s application=%s request_id=%s",
                actor.pk, application_id, request_id)
    result["stripe_enabled"] = settings.STRIPE_ENABLED
    return result

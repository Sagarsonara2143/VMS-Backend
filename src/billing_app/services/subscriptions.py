"""Access to a single platform application under explicit provider authorization."""

import logging
from uuid import UUID

from django.conf import settings

from src.tenant_app.services.onboarding import billing_application
from src.user_app.models import User

from ..selectors.subscription import subscription
from .catalog import require_billing
from .trials import start_trial

logger = logging.getLogger(__name__)


def manage_subscription(
    *, actor: User, application_id: UUID, request_id: str, plan_id: UUID | None = None
) -> tuple[dict, bool]:
    require_billing(actor)
    created = False
    with billing_application(
        actor=actor, application_id=application_id, lock=plan_id is not None
    ) as application:
        if plan_id is not None:
            _, created = start_trial(
                actor=actor, application=application, plan_id=plan_id, request_id=request_id
            )
        result = subscription(application.pk)
    logger.info(
        "Subscription review actor=%s application=%s started=%s request_id=%s",
        actor.pk, application_id, created, request_id,
    )
    result["stripe_enabled"] = settings.STRIPE_ENABLED
    return result, created

"""Send a registration invitation without creating or reserving a company."""

import logging
from math import ceil
from time import time
from uuid import UUID

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import salted_hmac

from common.mail import send_notification

from ..constants import INVITATION_COOLDOWN
from ..exception import RegistrationCooldown, RegistrationUnavailable

logger = logging.getLogger(__name__)


def invite_company(*, actor_id: UUID, request_id: str, name: str, code: str, admin_email: str) -> None:
    """Enforce a recipient cooldown independently of the authenticated actor throttle."""
    key = "company-invite:" + salted_hmac("company-invite", admin_email, algorithm="sha256").hexdigest()
    deadline = time() + INVITATION_COOLDOWN
    if not cache.add(key, deadline, INVITATION_COOLDOWN):
        logger.info("Company invitation throttled actor=%s request_id=%s", actor_id, request_id)
        raise RegistrationCooldown(max(1, ceil(cache.get(key, deadline) - time())))
    delivered = send_notification(
        recipient=admin_email,
        subject="Invitation to register your VMS company",
        heading=f"You're invited to register {name}",
        introduction=f"Your VMS platform administrator invited {name}. "
                     f"Use company code {code} and this email address to complete registration.",
        guidance="Complete your company details and verify your email. "
                 "You can then choose a subscription and activate your workspace.",
        link=f"{settings.FRONTEND_ORIGIN}/register",
        action="Register your company",
    )
    if not delivered:
        cache.delete(key)
        logger.warning("Company invitation failed actor=%s request_id=%s", actor_id, request_id)
        raise RegistrationUnavailable
    logger.info("Company invitation accepted actor=%s request_id=%s", actor_id, request_id)

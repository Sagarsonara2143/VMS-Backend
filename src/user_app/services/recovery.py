"""Password recovery using Django's expiring, password-bound tokens."""

import logging
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import default_token_generator
from django.db import transaction
from django.utils import timezone

from common.mail import send_notification
from ..exception import InvalidReset
from .invitations import resend_if_pending
from ..models import Authenticator, LoginSession, User

logger = logging.getLogger(__name__)


def request_reset(email: str) -> None:
    """Send a link only to an eligible account's stored address."""
    user = User.objects.filter(email=User.objects.normalize_email(email), is_active=True).first()
    if not user:
        return
    if not user.has_usable_password():
        resend_if_pending(user)
        return
    fragment = urlencode({"uid": user.pk, "token": default_token_generator.make_token(user)})
    link = f"{settings.FRONTEND_ORIGIN}/#reset?{fragment}"
    send_notification(
        recipient=user.email,
        subject="Reset your VMS password",
        heading="Reset your password",
        introduction=(
            "We received a request to reset your VMS password. "
            f"This single-use link expires in {settings.PASSWORD_RESET_TIMEOUT // 60} minutes."
        ),
        action="Reset my password",
        link=link,
        guidance="If you did not request this, ignore this email. Your password will stay the same.",
    )


@transaction.atomic
def reset_password(*, uid: UUID, token: str, new_password: str) -> None:
    """Lock before checking the proof so only one concurrent request succeeds."""
    user = User.objects.select_for_update().filter(pk=uid, is_active=True).first()
    if not user or not user.has_usable_password() or not default_token_generator.check_token(user, token):
        raise InvalidReset
    validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    Authenticator.objects.filter(user=user).update(challenge=None, expires_at=None)
    LoginSession.objects.filter(user=user, revoked_at=None).update(revoked_at=timezone.now())
    logger.info("Password reset completed actor=%s", user.pk)

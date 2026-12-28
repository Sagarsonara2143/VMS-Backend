"""Post-commit invitations never overwrite an existing account password."""

import logging
from functools import partial
from urllib.parse import urlencode
from uuid import UUID

from django.conf import settings
from django.contrib.auth.hashers import make_password
from django.contrib.auth.password_validation import validate_password
from django.contrib.auth.tokens import PasswordResetTokenGenerator
from django.db import transaction
from django.utils import timezone

from common.mail import send_notification
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.services.context import has_active_membership

from ..exception import InvalidReset
from ..models import AccountInvitation, User

logger = logging.getLogger(__name__)


class InvitationToken(PasswordResetTokenGenerator):
    key_salt = "vms.account.invitation"


invitation_token = InvitationToken()


def _send(user: User) -> None:
    fragment = urlencode({"uid": user.pk, "token": invitation_token.make_token(user)})
    link = f"{settings.FRONTEND_ORIGIN}/#invite?{fragment}"
    send_notification(
        recipient=user.email,
        subject="Set up your VMS account",
        heading="Welcome to VMS",
        introduction=(
            "Your company is active. Choose a password to finish setting up your administrator account. "
            f"This single-use link expires in {settings.PASSWORD_RESET_TIMEOUT // 60} minutes."
        ),
        action="Set up my account",
        link=link,
        guidance="If you were not expecting this invitation, ignore it.",
    )


def reserve_applicant(email: str) -> User | None:
    """Lock a verified identity or reserve one without sending a setup link."""
    user, created = User.objects.select_for_update().get_or_create(
        email=User.objects.normalize_email(email), defaults={"password": _unusable_password}
    )
    if not user.is_active:
        return None
    if created:
        AccountInvitation.objects.create(user=user)
    if not user.has_usable_password():
        if not AccountInvitation.objects.filter(user=user, accepted_at=None).exists():
            return None
    return user


def invite_or_get(email: str) -> User | None:
    """Send setup instructions only after activation commits."""
    user = reserve_applicant(email)
    if user and not user.has_usable_password():
        transaction.on_commit(partial(_send, user))
    return user


def _unusable_password() -> str:
    return make_password(None)


def resend_if_pending(user: User) -> None:
    if not AccountInvitation.objects.filter(user=user, accepted_at=None).exists():
        return
    try:
        if has_active_membership(actor_id=user.pk):
            _send(user)
    except IsolationUnavailableError:
        logger.warning("Invitation resend blocked by directory availability")


@transaction.atomic
def accept(*, uid: UUID, token: str, new_password: str) -> None:
    """Lock the identity so competing submissions cannot consume a link twice."""
    user = User.objects.select_for_update().filter(pk=uid, is_active=True).first()
    if not user or user.has_usable_password() or not invitation_token.check_token(user, token):
        raise InvalidReset
    invitation = AccountInvitation.objects.filter(user=user, accepted_at=None).first()
    if not invitation:
        raise InvalidReset
    validate_password(new_password, user)
    user.set_password(new_password)
    user.save(update_fields=["password"])
    invitation.accepted_at = timezone.now()
    invitation.save(update_fields=["accepted_at"])
    logger.info("Account invitation accepted actor=%s", uid)

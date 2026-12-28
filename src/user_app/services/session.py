"""Issue and rotate revocable JWT sessions for global identities only."""

import logging
from dataclasses import dataclass
from uuid import UUID

from django.conf import settings
from django.contrib.auth import authenticate
from django.db import transaction
from django.utils import timezone
from django.utils.crypto import constant_time_compare
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken, Token

from ..exception import SessionDenied
from ..models import LoginSession, User
from . import factor

logger = logging.getLogger(__name__)


@dataclass(frozen=True, repr=False)
class Credentials:
    """Keep credentials out of logs and implicit representations."""

    access: str
    refresh: str
    max_age: int


def _identity(token: Token) -> dict[str, UUID]:
    try:
        return {"pk": UUID(str(token["sid"])), "user_id": UUID(str(token["user_id"]))}
    except (KeyError, ValueError) as exc:
        raise SessionDenied from exc


def _refresh(raw: str) -> RefreshToken:
    try:
        return RefreshToken(raw)
    except TokenError as exc:
        raise SessionDenied from exc


def _verify(session: LoginSession) -> None:
    if settings.REQUIRE_STAFF_MFA and (session.user.is_staff or session.user.is_superuser):
        if not session.mfa_verified:
            raise SessionDenied
    if (
        session.revoked_at is not None
        or session.expires_at <= timezone.now()
        or not session.user.is_active
        or not constant_time_compare(
            session.password_stamp, session.user.get_session_auth_hash()
        )
    ):
        raise SessionDenied


def current_user(token: Token) -> User:
    """Recheck revocation, account state and password changes on every request."""
    try:
        session = LoginSession.objects.select_related("user").get(**_identity(token))
    except LoginSession.DoesNotExist as exc:
        raise SessionDenied from exc
    _verify(session)
    return session.user


def _issue(session: LoginSession) -> Credentials:
    refresh = RefreshToken.for_user(session.user)
    refresh["sid"] = str(session.pk)
    refresh["exp"] = int(session.expires_at.timestamp())
    access = refresh.access_token
    access["exp"] = min(access["exp"], refresh["exp"])
    session.refresh_id = refresh["jti"]
    session.save()
    return Credentials(str(access), str(refresh), max(0, refresh["exp"] - int(timezone.now().timestamp())))


def login(
    *, email: str, password: str, enroll: bool = False
) -> Credentials | factor.Challenge:
    """Authenticate through Django before creating any session state."""
    user = authenticate(email=email, password=password)
    if user is None or not user.is_active:
        raise SessionDenied
    with transaction.atomic():
        locked = User.objects.select_for_update().filter(pk=user.pk, is_active=True).first()
        if not locked or locked.password != user.password:
            raise SessionDenied
        pending = factor.begin(locked, enroll=enroll)
        if pending:
            return pending
        return _start(locked, mfa_verified=False)


def verify_factor(*, challenge: UUID, code: str) -> tuple[Credentials, list[str]]:
    """Commit failure counters even when the challenge is rejected."""
    with transaction.atomic():
        result = factor.consume(challenge, code)
        if result:
            user, codes = result
            return _start(user, mfa_verified=True), codes
    raise SessionDenied


def _start(user: User, *, mfa_verified: bool) -> Credentials:
    session = LoginSession(
        user=user,
        mfa_verified=mfa_verified,
        password_stamp=user.get_session_auth_hash(),
        expires_at=timezone.now() + RefreshToken.lifetime,
    )
    return _issue(session)


def rotate(raw: str) -> Credentials:
    """Consume a refresh ID exactly once, committing revocation before denial."""
    token = _refresh(raw)
    with transaction.atomic():
        try:
            session = (
                LoginSession.objects.select_for_update(of=("self",))
                .select_related("user")
                .get(**_identity(token))
            )
        except LoginSession.DoesNotExist as exc:
            raise SessionDenied from exc
        _verify(session)
        if constant_time_compare(session.refresh_id, token["jti"]):
            return _issue(session)
        session.revoked_at = timezone.now()
        session.save(update_fields=["revoked_at"])
    logger.warning("Refresh replay revoked session for actor=%s", session.user_id)
    raise SessionDenied


def logout(raw: str) -> None:
    """Idempotently revoke the session identified by a signed refresh token."""
    if not raw:
        return
    try:
        identity = _identity(_refresh(raw))
    except SessionDenied:
        return
    LoginSession.objects.filter(**identity, revoked_at=None).update(revoked_at=timezone.now())

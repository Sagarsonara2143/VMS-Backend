"""Account enrollment and single-use second-factor challenges."""

import hashlib
import secrets
import uuid
from dataclasses import dataclass
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from ..constants import MFA_ATTEMPTS, MFA_CHALLENGE_SECONDS, RECOVERY_CODE_COUNT
from ..exception import FactorUnavailable, SessionDenied
from ..models import Authenticator, LoginSession, RecoveryCode, User


@dataclass(frozen=True, repr=False)
class Challenge:
    challenge: uuid.UUID
    setup_key: str | None = None


def _tools():
    """Load optional MFA dependencies only when needed. Never fall back to login."""
    try:
        import pyotp
        from cryptography.fernet import Fernet
        return pyotp, Fernet(settings.VMS_MFA_KEY.encode())
    except (ImportError, ValueError, TypeError) as exc:
        raise FactorUnavailable from exc


def begin(user: User, *, enroll: bool = False) -> Challenge | None:
    """Caller holds the user lock. Replace pending keys, never active factors."""
    factor = Authenticator.objects.filter(user=user).first()
    enabled = factor is not None and factor.is_enabled
    if enroll and enabled:
        raise SessionDenied
    if not enabled and not enroll and not (settings.REQUIRE_STAFF_MFA and (user.is_staff or user.is_superuser)):
        return None
    otp, cipher = _tools()
    key = None
    if not enabled:
        key = otp.random_base32()
        factor = factor or Authenticator(user=user)
        factor.encrypted_secret = cipher.encrypt(key.encode())
    factor.challenge = uuid.uuid4()
    factor.attempts = 0
    factor.expires_at = timezone.now() + timedelta(seconds=MFA_CHALLENGE_SECONDS)
    factor.save()
    return Challenge(factor.challenge, key)


def _digest(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()


def _valid(factor: Authenticator, code: str) -> bool:
    if factor.is_enabled and len(code) == 32:
        count, _ = RecoveryCode.objects.filter(factor=factor, digest=_digest(code)).delete()
        return count == 1
    if len(code) != 6 or not code.isascii() or not code.isdigit():
        return False
    otp, cipher = _tools()
    from cryptography.fernet import InvalidToken

    try:
        totp = otp.TOTP(cipher.decrypt(bytes(factor.encrypted_secret)).decode())
    except InvalidToken as exc:
        raise FactorUnavailable from exc
    now = timezone.now()
    step = totp.timecode(now)
    if step <= factor.last_step or not totp.verify(code, for_time=now):
        return False
    factor.last_step = step
    return True


@transaction.atomic
def consume(challenge: uuid.UUID, code: str) -> tuple[User, list[str]] | None:
    """Persist failed attempts and serialize consumption with password changes."""
    user_id = Authenticator.objects.filter(challenge=challenge).values_list("user_id", flat=True).first()
    if not user_id:
        return None
    user = User.objects.select_for_update().filter(pk=user_id, is_active=True).first()
    if not user:
        return None
    factor = Authenticator.objects.select_for_update().filter(user=user, challenge=challenge).first()
    if not factor or not factor.expires_at or factor.expires_at <= timezone.now():
        return None
    if not _valid(factor, code):
        factor.attempts += 1
        if factor.attempts >= MFA_ATTEMPTS:
            factor.challenge = None
        factor.save(update_fields=["attempts", "challenge"])
        return None

    codes = []
    if not factor.is_enabled:
        factor.is_enabled = True
        codes = [secrets.token_hex(16) for _ in range(RECOVERY_CODE_COUNT)]
        RecoveryCode.objects.bulk_create([
            RecoveryCode(factor=factor, digest=_digest(value)) for value in codes
        ])
        LoginSession.objects.filter(user=user, revoked_at=None).update(revoked_at=timezone.now())
    factor.challenge = None
    factor.expires_at = None
    factor.save()
    return user, codes

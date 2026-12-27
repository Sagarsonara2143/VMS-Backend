"""Verify a public company submission before reserving an applicant identity."""

import json
from secrets import token_hex

from django.core.cache import cache
from django.core.mail import send_mail
from django.utils.crypto import salted_hmac

from ..constants import REGISTRATION_CODE_LENGTH, REGISTRATION_COOLDOWN, REGISTRATION_TTL
from ..exception import InvalidRegistrationCode, RegistrationCooldown, RegistrationUnavailable
from ..models import CompanyApplication
from .onboarding import submit_verified


def _key(fields: dict, code: str) -> str:
    """Bind the proof to every normalized input without caching company details."""
    payload = json.dumps([fields, code], sort_keys=True)
    return "registration:" + salted_hmac("company.registration", payload, algorithm="sha256").hexdigest()


def request_code(fields: dict) -> None:
    email = fields["admin_email"]
    cooldown = _key({"email": email}, "cooldown")
    if not cache.add(cooldown, True, REGISTRATION_COOLDOWN):
        raise RegistrationCooldown
    code = token_hex(REGISTRATION_CODE_LENGTH // 2)
    key = _key(fields, code)
    cache.set(key, True, REGISTRATION_TTL)
    try:
        sent = send_mail(
            "Verify your VMS company application",
            f"Enter {code} in VMS within {REGISTRATION_TTL // 60} minutes. "
            "Do not share this code. Ignore this email if you did not start registration.",
            None, [email],
        )
        if not sent:
            raise RegistrationUnavailable
    except (OSError, RegistrationUnavailable) as exc:
        cache.delete_many([key, cooldown])
        raise RegistrationUnavailable from exc


def verify(*, application: dict, verification_code: str, request_id: str) -> CompanyApplication:
    """Consume once, even when simultaneous requests present the same proof."""
    key = _key(application, verification_code.lower())
    if not cache.get(key) or not cache.delete(key):
        raise InvalidRegistrationCode
    return submit_verified(fields=application, request_id=request_id)

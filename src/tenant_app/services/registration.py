"""Verify a public company submission before reserving an applicant identity."""

import json
from math import ceil
from secrets import token_hex
from time import time

from django.core.cache import cache
from django.utils.crypto import salted_hmac

from common.mail import send_notification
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
    deadline = time() + REGISTRATION_COOLDOWN
    if not cache.add(cooldown, deadline, REGISTRATION_COOLDOWN):
        remaining = cache.get(cooldown, deadline) - time()
        raise RegistrationCooldown(max(1, ceil(remaining)))
    code = token_hex(REGISTRATION_CODE_LENGTH // 2)
    key = _key(fields, code)
    if not send_notification(
        recipient=email,
        subject="Verify your VMS company application",
        heading="Verify your email address",
        introduction=f"Enter this code on the registration screen within {REGISTRATION_TTL // 60} minutes.",
        code=code,
        guidance="Never share this code. If you did not start a registration, ignore this email.",
    ):
        cache.delete(cooldown)
        raise RegistrationUnavailable

    # Publish the replacement only after SMTP accepts it. A failed resend
    # must leave the original proof usable until its own deadline.
    current = _key(fields, "current")
    previous = cache.get(current)
    cache.set(key, True, REGISTRATION_TTL)
    cache.set(current, key, REGISTRATION_TTL)
    if previous and previous != key:
        cache.delete(previous)
    cache.set(cooldown, time() + REGISTRATION_COOLDOWN, REGISTRATION_COOLDOWN)


def verify(*, application: dict, verification_code: str, request_id: str) -> CompanyApplication:
    """Consume once, even when simultaneous requests present the same proof."""
    key = _key(application, verification_code.lower())
    current = _key(application, "current")
    if cache.get(current) != key or not cache.get(key) or not cache.delete(key):
        raise InvalidRegistrationCode
    # submit_verified exits its durable transaction before we attempt delivery.
    record = submit_verified(fields=application, request_id=request_id)
    send_notification(
        recipient=application["admin_email"],
        subject="VMS company application received",
        heading="Your application is pending",
        introduction=(
            f"Company code: {application['code']}. We received your application. "
            "Activation requires billing validation and provider approval."
        ),
        guidance=(
            "Already have a VMS account? Sign in with this email and search Company applications "
            "by company code. New administrators receive a password setup link after activation. "
            "You do not need to submit again."
        ),
    )
    return record

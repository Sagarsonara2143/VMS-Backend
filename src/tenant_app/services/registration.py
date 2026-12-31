"""Verify a public company submission before reserving an applicant identity."""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from math import ceil
from secrets import randbelow
from time import time
from uuid import UUID

from django.conf import settings
from django.core import signing
from django.core.cache import cache
from django.utils.crypto import salted_hmac

from common.mail import send_notification
from ..constants import REGISTRATION_CODE_LENGTH, REGISTRATION_COOLDOWN, REGISTRATION_MAX_FAILURES, REGISTRATION_TTL
from ..exception import (
    ApplicationConflict, CompanyCodeTaken, InvalidRegistrationCode, RegistrationCooldown, RegistrationUnavailable,
    TenantAccessDeniedError,
)
from ..models import CompanyApplication
from ..selectors.applications import code_reserved, pending_receipt
from .onboarding import _set_scope, _transaction, lock_payment_application, submit_verified


def _key(fields: dict, code: str) -> str:
    """Bind the proof to every normalized input without caching company details."""
    payload = json.dumps([fields, code], sort_keys=True)
    return "registration:" + salted_hmac("company.registration", payload, algorithm="sha256").hexdigest()


def check_code(code: str) -> None:
    if code_reserved(code):
        raise CompanyCodeTaken


def request_code(fields: dict) -> None:
    check_code(fields["code"])
    email = fields["admin_email"]
    cooldown = _key({"email": email}, "cooldown")
    deadline = time() + REGISTRATION_COOLDOWN
    if not cache.add(cooldown, deadline, REGISTRATION_COOLDOWN):
        remaining = cache.get(cooldown, deadline) - time()
        raise RegistrationCooldown(max(1, ceil(remaining)))
    current = _key(fields, "current")
    previous = cache.get(current)
    while True:
        code = str(randbelow(10 ** REGISTRATION_CODE_LENGTH)).zfill(REGISTRATION_CODE_LENGTH)
        key = _key(fields, code)
        if key != previous:
            break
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
    cache.set(key, 0, REGISTRATION_TTL)
    cache.set(current, key, REGISTRATION_TTL)
    if previous:
        cache.delete(previous)
    cache.set(cooldown, time() + REGISTRATION_COOLDOWN, REGISTRATION_COOLDOWN)


def payment_token(record: CompanyApplication) -> str:
    return signing.dumps(str(record.pk), salt="vms.pending-payment")


def verify(*, application: dict, verification_code: str, request_id: str) -> CompanyApplication:
    """Keep the original deadline if the registration transaction rolls back."""
    key = _key(application, verification_code)
    current = _key(application, "current")
    # Serialize guesses against the issued challenge, not the guessed digits.
    claim = current + ":busy"
    if not cache.add(claim, True, REGISTRATION_TTL):
        raise InvalidRegistrationCode
    try:
        issued = cache.get(current)
        if not issued or cache.get(issued) is None:
            raise InvalidRegistrationCode
        if issued != key:
            try:
                failures = cache.incr(issued)
            except ValueError:
                # Challenge expired between lookup and increment.
                raise InvalidRegistrationCode from None
            if failures >= REGISTRATION_MAX_FAILURES:
                cache.delete(issued)
            raise InvalidRegistrationCode
        record = submit_verified(fields=application, request_id=request_id)
        cache.delete(key)
    finally:
        cache.delete(claim)
    _send_receipt(record)
    return record


def resume_payment(*, code: str, admin_email: str) -> None:
    """Respond identically for missing, mismatched and previously completed registrations."""
    email = admin_email.lower()
    if not cache.add(_key({"email": email}, "resume"), True, REGISTRATION_COOLDOWN):
        return
    record = pending_receipt(code, email)
    if record:
        _send_receipt(record)


def _send_receipt(record: CompanyApplication) -> None:
    send_notification(
        recipient=record.admin_email,
        subject="Choose a plan for your VMS company",
        heading="Your registration is saved",
        introduction=f"Company code: {record.code}. Choose a subscription to activate your company.",
        link=f"{settings.FRONTEND_ORIGIN}/#subscribe?token={payment_token(record)}",
        action="Continue to plans",
        guidance=(
            "This private link expires in 7 days. If checkout is interrupted, use it to resume. "
            "After payment we will email a one-time password setup link."
        ),
    )


def payment_application_id(token: str) -> UUID:
    try:
        return UUID(signing.loads(token, salt="vms.pending-payment", max_age=7 * 86400))
    except (signing.BadSignature, ValueError, TypeError, AttributeError):
        raise TenantAccessDeniedError from None


@contextmanager
def pending_application(token: str) -> Iterator[CompanyApplication]:
    """A signed capability grants checkout only for this verified applicant."""
    application_id = payment_application_id(token)
    with _transaction():
        try:
            if lock_payment_application(application_id, using="default"):
                raise ApplicationConflict
            application = CompanyApplication.objects.select_related("applicant").get(pk=application_id)
        except CompanyApplication.DoesNotExist:
            raise TenantAccessDeniedError from None
        actor = application.applicant
        if (actor.is_staff or actor.is_superuser or not actor.is_active
                or actor.email != application.admin_email or actor.has_usable_password()):
            raise ApplicationConflict
        _set_scope(actor, provider=False)
        yield application

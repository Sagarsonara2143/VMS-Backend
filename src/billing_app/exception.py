"""Billing domain errors."""


class BillingConflict(Exception):
    """The plan or subscription conflicts with existing terms."""


class BillingDenied(Exception):
    """An explicit billing grant is required."""


class BillingUnavailable(Exception):
    """Billing storage is unavailable."""


class InvalidPaymentEvent(Exception):
    """The request cannot be authenticated as a supported Stripe event."""

"""Tenant domain errors."""


class TenantAccessDeniedError(Exception):
    """No visible tenant matches the requested identity."""


class IsolationUnavailableError(Exception):
    """The database cannot enforce tenant scope under the current role."""


class ApplicationConflict(Exception):
    """Duplicate company code, unavailable administrator or stale operation."""


class CompanyCodeTaken(ApplicationConflict):
    """A pending or provisioned company already owns the normalized code."""


class ProviderAccessDenied(Exception):
    """The current account cannot manage platform applications."""


class InvalidRegistrationCode(Exception):
    """Invalid, expired or already consumed verification code."""


class RegistrationUnavailable(Exception):
    """Verification email could not be sent."""


class RegistrationCooldown(Exception):
    """A verification email was requested too recently."""

    def __init__(self, wait: int) -> None:
        self.wait = wait
        super().__init__("Registration email cooldown is active.")

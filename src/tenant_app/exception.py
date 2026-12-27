"""Tenant domain errors."""


class TenantAccessDeniedError(Exception):
    """No visible tenant matches the requested identity."""


class IsolationUnavailableError(Exception):
    """The database cannot enforce tenant scope under the current role."""


class ApplicationConflict(Exception):
    """Duplicate company code, unavailable administrator or stale operation."""


class ProviderAccessDenied(Exception):
    """The current account cannot manage platform applications."""

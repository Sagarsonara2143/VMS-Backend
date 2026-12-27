"""Account domain failures."""


class SessionDenied(Exception):
    """Credentials or session state do not permit authentication."""


class FactorUnavailable(Exception):
    """The configured authenticator cannot be used safely."""


class InvalidReset(Exception):
    """The recovery proof is invalid or no longer usable."""

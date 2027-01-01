"""Public lookup deliberately uses the same unavailable error for every rejected reference."""


class GateReferenceUnavailable(Exception):
    """The reference, gate, branch, company or paid access is unavailable."""

"""Expected role management failures."""


class RoleAccessDenied(Exception):
    """The actor cannot perform this operation."""


class RoleConflict(Exception):
    """The company already has this role name."""


class RoleTargetUnavailable(Exception):
    """No accessible role or membership exists."""

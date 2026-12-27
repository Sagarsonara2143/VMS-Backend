"""Authorization shared by tenant services and API operations."""

from .enums import Permission
from .exception import RoleAccessDenied


def require_permission(granted: set[str], required: Permission) -> None:
    if required not in Permission.values or required not in granted:
        raise RoleAccessDenied


def require_delegable(granted: set[str], requested: set[str]) -> None:
    """Prevent creating or assigning capabilities outside the actor's grant."""
    if not requested or not requested <= granted or not requested <= set(Permission.values):
        raise RoleAccessDenied

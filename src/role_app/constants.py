"""Explicit capabilities for the protected onboarding role."""

from .enums import Permission, SystemRole

SYSTEM_ROLE_GRANTS = {
    SystemRole.ADMIN: frozenset({
        Permission.VIEW, Permission.CREATE, Permission.ASSIGN, Permission.ORGANIZATION, Permission.BRANCH, Permission.GATE,
    }),
}
ROLE_PAGE_SIZE = 25

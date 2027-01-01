"""Tenant-level capabilities implemented by the current applications."""

from django.db import models


class Permission(models.TextChoices):
    VIEW = "roles.view", "View roles"
    CREATE = "roles.create", "Create custom roles"
    ASSIGN = "roles.assign", "Grant and revoke roles"
    ORGANIZATION = "organization.manage", "Manage all company locations"
    BRANCH = "organization.branch", "Manage employees and gates at assigned branches"
    GATE = "security.gate", "Operate explicitly assigned gates"


class SystemRole(models.TextChoices):
    ADMIN = "client_admin", "Client Super Admin"


class RoleAction(models.TextChoices):
    CREATE = "create"
    GRANT = "grant"
    REVOKE = "revoke"

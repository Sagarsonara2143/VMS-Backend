"""Immutable permission sets and tenant-scoped role assignments."""

from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower, Trim

from ..enums import Permission, RoleAction, SystemRole


class Role(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    name = models.CharField(max_length=100)
    system_key = models.CharField(max_length=32, choices=SystemRole.choices, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower(Trim("name")), "tenant", name="role_name_in_tenant"),
            models.UniqueConstraint(fields=["tenant", "id"], name="role_tenant_identity"),
            models.UniqueConstraint(
                fields=["tenant", "system_key"], condition=~models.Q(system_key=""),
                name="role_system_once",
            ),
            models.CheckConstraint(
                condition=models.Q(name__regex=r"\S", system_key__in=["", *SystemRole.values]),
                name="role_valid_identity",
            ),
        ]


class RolePermission(models.Model):
    role = models.ForeignKey(Role, related_name="grants", on_delete=models.CASCADE)
    code = models.CharField(max_length=64, choices=Permission.choices)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["role", "code"], name="role_permission_once"),
            models.CheckConstraint(condition=models.Q(code__in=Permission.values), name="role_valid_code"),
        ]


class Assignment(models.Model):
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    role = models.ForeignKey(Role, related_name="assignments", on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "user", "role"], name="role_assignment_once"),
        ]


class RoleEvent(models.Model):
    """Store identifiers only. Runtime access is insert-only."""
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)

    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    role = models.ForeignKey(Role, on_delete=models.PROTECT)
    actor_id = models.UUIDField()
    target_id = models.UUIDField(null=True)
    action = models.CharField(max_length=16, choices=RoleAction.choices)
    request_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

"""Company directory and the explicit boundary between users and companies."""

from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower, Trim

from ..enums import TenantStatus


class Tenant(models.Model):
    """Platform directory record. Activation is a separate business operation."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    code = models.CharField(max_length=64)
    name = models.CharField(max_length=200)
    status = models.CharField(
        max_length=16, choices=TenantStatus.choices, default=TenantStatus.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(Lower(Trim("code")), name="tenant_code_unique"),
            models.CheckConstraint(
                condition=models.Q(status__in=TenantStatus.values), name="tenant_status_valid"
            ),
            models.CheckConstraint(
                condition=models.Q(code__regex=r"\S", name__regex=r"\S"),
                name="tenant_identity_not_blank",
            ),
        ]


class Membership(models.Model):
    """Each customer identity belongs to one company."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey(Tenant, on_delete=models.PROTECT, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, db_index=False)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "tenant"], name="membership_user_tenant_unique"),
            models.UniqueConstraint(fields=["user"], name="membership_one_company"),
        ]

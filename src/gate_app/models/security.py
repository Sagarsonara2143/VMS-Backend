"""Explicit gate assignments, rotatable registration references and immutable audit events."""

from uuid import uuid4

from django.conf import settings
from django.db import models


class GuardAssignment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    gate = models.ForeignKey("gate_app.Gate", on_delete=models.PROTECT)
    branch = models.ForeignKey("organization_app.Branch", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "gate", "user"], name="guard_once_at_gate")]


class GateRegistration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    gate = models.ForeignKey("gate_app.Gate", on_delete=models.PROTECT)
    branch = models.ForeignKey("organization_app.Branch", on_delete=models.PROTECT)
    token_digest = models.CharField(max_length=64, unique=True)
    version = models.PositiveIntegerField(default=1)
    enabled = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "gate"], name="registration_once_at_gate"),
            models.CheckConstraint(condition=models.Q(version__gte=1), name="registration_positive_version"),
        ]


class GateSecurityEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    gate = models.ForeignKey("gate_app.Gate", on_delete=models.PROTECT)
    actor_id = models.UUIDField()
    target_user_id = models.UUIDField(null=True)
    operation = models.CharField(max_length=32)
    request_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

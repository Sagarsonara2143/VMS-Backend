"""Versioned tenant privacy notices; no default legal wording is supplied."""

from uuid import uuid4

from django.db import models


class PrivacyNotice(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    translations = models.JSONField()
    consent_required = models.BooleanField(default=True)
    approved = models.BooleanField(default=False)
    created_by = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "version"], name="privacy_version_in_company"),
            models.UniqueConstraint(fields=["tenant", "id"], name="privacy_scope_key"),
        ]

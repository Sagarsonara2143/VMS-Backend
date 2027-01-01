"""Registration configuration and visits retain the exact notice and policy version."""

from uuid import uuid4

from django.db import models

from src.organization_app.models import Master
from ..enums import RegistrationMode, VisitState


class VisitorType(Master):
    pass


class RegistrationPolicy(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    branch = models.ForeignKey("organization_app.Branch", on_delete=models.PROTECT)
    visitor_type = models.ForeignKey(VisitorType, on_delete=models.PROTECT)
    notice = models.ForeignKey("privacy_app.PrivacyNotice", on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    fields = models.JSONField(default=dict)
    upload_limits = models.JSONField(default=dict)
    host_required = models.BooleanField(default=True)
    induction_required = models.BooleanField(default=True)
    mobile_otp_required = models.BooleanField(default=False)
    approved = models.BooleanField(default=False)
    enabled = models.BooleanField(default=True)
    created_by = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "visitor_type", "version"], name="registration_policy_version"),
            models.UniqueConstraint(fields=["tenant", "id"], name="registration_policy_scope"),
        ]


class Visit(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    branch = models.ForeignKey("organization_app.Branch", on_delete=models.PROTECT)
    gate = models.ForeignKey("gate_app.Gate", on_delete=models.PROTECT)
    policy = models.ForeignKey(RegistrationPolicy, on_delete=models.PROTECT)
    visitor_type = models.ForeignKey(VisitorType, on_delete=models.PROTECT)
    purpose = models.ForeignKey("organization_app.VisitPurpose", on_delete=models.PROTECT)
    host = models.ForeignKey("organization_app.Employee", null=True, on_delete=models.PROTECT)
    full_name = models.CharField(max_length=150)
    visit_date = models.DateField()
    details = models.JSONField(default=dict)
    mode = models.CharField(max_length=20, choices=RegistrationMode.choices)
    state = models.CharField(max_length=24, choices=VisitState.choices)
    request_key = models.UUIDField()
    request_digest = models.CharField(max_length=64)
    receipt_digest = models.CharField(max_length=64, unique=True)
    assisting_actor = models.UUIDField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "request_key"], name="registration_request_once"),
            models.UniqueConstraint(fields=["tenant", "id"], name="visit_scope_key"),
        ]


class ConsentEvidence(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    visit = models.OneToOneField(Visit, on_delete=models.PROTECT)
    notice = models.ForeignKey("privacy_app.PrivacyNotice", on_delete=models.PROTECT)
    accepted = models.BooleanField()
    language = models.CharField(max_length=16)
    assisting_actor = models.UUIDField(null=True)
    created_at = models.DateTimeField(auto_now_add=True)


class RegistrationEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    target_id = models.UUIDField()
    actor_id = models.UUIDField(null=True)
    operation = models.CharField(max_length=32)
    request_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)


class RegistrationUpload(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    gate = models.ForeignKey("gate_app.Gate", on_delete=models.PROTECT)
    policy = models.ForeignKey(RegistrationPolicy, on_delete=models.PROTECT)
    request_key = models.UUIDField()
    category = models.CharField(max_length=32)
    mime = models.CharField(max_length=64)
    size = models.PositiveIntegerField()
    storage_key = models.CharField(max_length=100)
    consent = models.BooleanField(default=False)
    language = models.CharField(max_length=16, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["tenant", "request_key", "category"], name="registration_upload_once")]

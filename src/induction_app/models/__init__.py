"""Immutable safety content and server-assessed completion evidence."""

from uuid import uuid4

from django.db import models


class InductionContent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    branch = models.ForeignKey("organization_app.Branch", on_delete=models.PROTECT)
    visitor_type = models.ForeignKey("visitor_app.VisitorType", on_delete=models.PROTECT)
    version = models.PositiveIntegerField()
    translations = models.JSONField()
    duration_seconds = models.PositiveIntegerField(default=180)
    pass_mark = models.PositiveSmallIntegerField(default=80)
    max_attempts = models.PositiveSmallIntegerField(default=3)
    approved = models.BooleanField(default=False)
    enabled = models.BooleanField(default=True)
    created_by = models.UUIDField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "branch", "visitor_type", "version"], name="induction_content_version"),
            models.UniqueConstraint(fields=["tenant", "id"], name="induction_content_scope"),
        ]


class InductionProgress(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    visit = models.ForeignKey("visitor_app.Visit", on_delete=models.PROTECT)
    content = models.ForeignKey(InductionContent, on_delete=models.PROTECT)
    language = models.CharField(max_length=16)
    seconds = models.PositiveIntegerField(default=0)
    attempts = models.PositiveSmallIntegerField(default=0)
    passed = models.BooleanField(default=False)
    started_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "visit", "content"], name="induction_progress_once"),
            models.UniqueConstraint(fields=["tenant", "id"], name="induction_progress_scope"),
        ]


class InductionAttempt(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    progress = models.ForeignKey(InductionProgress, on_delete=models.PROTECT)
    number = models.PositiveSmallIntegerField()
    score = models.PositiveSmallIntegerField()
    acknowledged = models.BooleanField()
    passed = models.BooleanField()
    assisting_actor = models.UUIDField(null=True)
    request_key = models.UUIDField(default=uuid4)
    request_digest = models.CharField(max_length=64, default="")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "progress", "number"], name="induction_attempt_once"),
            models.UniqueConstraint(fields=["tenant", "progress", "request_key"], name="induction_attempt_request_once"),
        ]

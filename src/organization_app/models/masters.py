"""Tenant-owned organization records with stable codes."""

from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower

from ..enums import BranchType, EmploymentStatus


class Master(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    code = models.SlugField(max_length=64, db_index=False)
    name = models.CharField(max_length=150)
    is_active = models.BooleanField(default=True)
    updated_at = models.DateTimeField(auto_now=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint("tenant", Lower("code"), name="%(class)s_company_code"),
            models.UniqueConstraint(fields=["tenant", "id"], name="%(class)s_scope_key"),
            models.CheckConstraint(
                condition=models.Q(name__regex=r"\S", code__regex=r"^[a-zA-Z0-9_-]+$"),
                name="%(class)s_valid_label",
            ),
        ]


class Branch(Master):
    kind = models.CharField(max_length=16, choices=BranchType.choices)
    address = models.CharField(max_length=300)


class Department(Master):
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)

    class Meta(Master.Meta):
        constraints = Master.Meta.constraints + [
            models.UniqueConstraint(fields=["tenant", "branch", "id"], name="department_branch_key")
        ]


class Designation(Master):
    grade = models.CharField(max_length=50, blank=True)


class VisitPurpose(Master):
    """Company-owned reason for a visit; public intake will reference active records."""

    description = models.CharField(max_length=500, blank=True)


class Employee(Master):
    department = models.ForeignKey(Department, on_delete=models.PROTECT)
    designation = models.ForeignKey(Designation, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)
    email = models.EmailField()
    mobile = models.CharField(max_length=32)
    is_host = models.BooleanField()
    status = models.CharField(max_length=16, choices=EmploymentStatus.choices)


class BranchAccess(models.Model):
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    branch = models.ForeignKey(Branch, on_delete=models.PROTECT)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["tenant", "user", "branch"], name="branch_access_once")
        ]


class MasterEvent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    tenant = models.ForeignKey("tenant_app.Tenant", on_delete=models.PROTECT)
    actor_id = models.UUIDField()
    resource = models.CharField(max_length=32)
    target_id = models.UUIDField()
    branch_id = models.UUIDField(null=True)
    operation = models.CharField(max_length=32)
    request_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

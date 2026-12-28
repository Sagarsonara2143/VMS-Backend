"""Platform applications remain separate from tenant data until activation."""

from uuid import uuid4

from django.conf import settings
from django.db import models
from django.db.models.functions import Lower, Trim

from ..enums import CompanyAction, DateFormat


class CompanyApplication(models.Model):
    """Capture onboarding inputs without granting membership."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    applicant = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    tenant = models.OneToOneField("Tenant", null=True, on_delete=models.PROTECT)
    name = models.CharField(max_length=200)
    legal_name = models.CharField(max_length=200)
    code = models.SlugField(max_length=64, db_index=False)
    industry = models.CharField(max_length=100)
    address = models.CharField(max_length=300)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    postcode = models.CharField(max_length=20)
    country = models.CharField(max_length=100)
    contact_name = models.CharField(max_length=150)
    contact_email = models.EmailField()
    contact_phone = models.CharField(max_length=32)
    admin_email = models.EmailField()
    timezone = models.CharField(max_length=64)
    date_format = models.CharField(max_length=10, choices=DateFormat.choices)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        permissions = [("manage_companies", "Review and provision companies")]
        constraints = [
            models.UniqueConstraint(Lower(Trim("admin_email")), name="one_company_per_admin_email"),
            models.UniqueConstraint(Lower(Trim("code")), name="application_code_unique"),
        ]


class CompanyEvent(models.Model):
    """Append-only application and lifecycle history."""

    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    application = models.ForeignKey(CompanyApplication, on_delete=models.PROTECT)
    actor_id = models.UUIDField()
    action = models.CharField(max_length=16, choices=CompanyAction.choices)
    reason = models.CharField(max_length=300, blank=True)
    request_id = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)

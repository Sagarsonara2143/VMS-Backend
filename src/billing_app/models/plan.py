"""Immutable platform pricing terms. New terms require a distinct code."""

from uuid import uuid4

from django.conf import settings
from django.db import models

from ..constants import MAX_TRIAL_DAYS
from ..enums import Cycle


class Plan(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid4, editable=False)
    code = models.CharField(max_length=40, unique=True)
    name = models.CharField(max_length=100)
    price = models.DecimalField(max_digits=12, decimal_places=2)
    currency = models.CharField(max_length=3)
    cycle = models.CharField(max_length=10, choices=Cycle.choices)
    trial_days = models.PositiveSmallIntegerField(default=0)
    employee_limit = models.PositiveIntegerField(default=100)
    gate_limit = models.PositiveIntegerField(default=5)
    storage_gb = models.PositiveIntegerField(default=10)
    grace_days = models.PositiveSmallIntegerField(default=3)
    is_visible = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True)
    featured = models.BooleanField(default=False)
    branch_limit = models.PositiveIntegerField()
    monthly_visit_limit = models.PositiveIntegerField()
    visitors = models.BooleanField()
    appointments = models.BooleanField()
    reports = models.BooleanField()
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    created_at = models.DateTimeField(auto_now_add=True)
    request_id = models.CharField(max_length=64)

    class Meta:
        permissions = [("manage_billing", "Manage platform billing")]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(employee_limit__gt=0, gate_limit__gt=0, storage_gb__gt=0,
                                   grace_days__lte=30) & (
                    models.Q(is_visible=False) | models.Q(price__gt=0, trial_days=0)
                ),
                name="paid_plan_bounds",
            ),
            models.CheckConstraint(
                condition=models.Q(
                    price__gte=0, trial_days__lte=MAX_TRIAL_DAYS, branch_limit__gt=0,
                    monthly_visit_limit__gt=0, cycle__in=Cycle.values,
                    code__regex=r"^[a-z0-9][a-z0-9_-]*$", currency__regex=r"^[A-Z]{3}$",
                    name__regex=r"\S",
                ),
                name="billing_plan_terms",
            ),
            models.CheckConstraint(
                condition=models.Q(visitors=True) | models.Q(appointments=True) | models.Q(reports=True),
                name="billing_plan_module",
            ),
        ]

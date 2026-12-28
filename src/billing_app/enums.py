"""Supported catalog choices."""

from django.db import models


class Cycle(models.TextChoices):
    MONTHLY = "monthly", "Monthly"
    ANNUAL = "annual", "Annual"


class Module(models.TextChoices):
    VISITORS = "visitors", "Visitors"
    APPOINTMENTS = "appointments", "Appointments"
    REPORTS = "reports", "Reports"

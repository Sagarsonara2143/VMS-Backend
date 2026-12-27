"""Master data choices."""

from django.db.models import TextChoices


class BranchType(TextChoices):
    PLANT = "plant", "Plant"
    OFFICE = "office", "Office"
    WAREHOUSE = "warehouse", "Warehouse"
    HEAD = "ho", "Head office"


class EmploymentStatus(TextChoices):
    ACTIVE = "active", "Active"
    LEAVE = "leave", "On leave"
    RESIGNED = "resigned", "Resigned"

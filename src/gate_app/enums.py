"""Gate types and movement directions."""

from django.db.models import TextChoices


class GateType(TextChoices):
    MAIN = "main", "Main"
    MATERIAL = "material", "Material"
    CONTRACTOR = "contractor", "Contractor"


class Direction(TextChoices):
    ENTRY = "entry", "Entry"
    EXIT = "exit", "Exit"
    BOTH = "both", "Entry and exit"

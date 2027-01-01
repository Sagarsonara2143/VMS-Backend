"""Physical gates registered against a branch."""

from django.db import models

from src.organization_app.models import Master

from ..enums import Direction, GateType
from .security import GateRegistration, GateSecurityEvent, GuardAssignment


class Gate(Master):
    branch = models.ForeignKey("organization_app.Branch", on_delete=models.PROTECT)
    kind = models.CharField(max_length=16, choices=GateType.choices)
    direction = models.CharField(max_length=8, choices=Direction.choices)


__all__ = ["Gate", "GateRegistration", "GateSecurityEvent", "GuardAssignment"]

"""Tenant-relative gate security routes; the public resolver is mounted separately."""

from django.urls import path

from .views.security import (
    AssignedGatesView, DisableGateRegistrationView, GateGuardsView, GateRegistrationView,
)

app_name = "gate_app"
urlpatterns = [
    path("gates/<uuid:gate_id>/guards/", GateGuardsView.as_view(), name="guards"),
    path("gates/<uuid:gate_id>/registration/", GateRegistrationView.as_view(), name="registration"),
    path("gates/<uuid:gate_id>/registration/disable/", DisableGateRegistrationView.as_view(), name="disable-registration"),
    path("security/gates/", AssignedGatesView.as_view(), name="assigned-gates"),
]

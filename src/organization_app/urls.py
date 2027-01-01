"""Explicit resource paths for the shared master maintenance workflow."""

from django.urls import path

from src.gate_app.models import Gate
from .models import Branch, Department, Designation, Employee, VisitPurpose
from .serializers.masters import (
    BranchSerializer, DepartmentSerializer, DesignationSerializer, EmployeeSerializer, GateSerializer, VisitPurposeSerializer,
)
from .views.masters import BranchAccessView, DashboardView, EmployeeImportView, MasterView

app_name = "organization_app"
urlpatterns = [
    path("employees/import/", EmployeeImportView.as_view(), name="employee-import"),
    path("branches/<uuid:pk>/access/", BranchAccessView.as_view(), name="branch-access"),
    path("dashboard/", DashboardView.as_view(), name="dashboard"),
]
for resource, model, serializer in (
    ("branches", Branch, BranchSerializer),
    ("departments", Department, DepartmentSerializer),
    ("designations", Designation, DesignationSerializer),
    ("employees", Employee, EmployeeSerializer),
    ("gates", Gate, GateSerializer),
    ("visit-purposes", VisitPurpose, VisitPurposeSerializer),
):
    view = MasterView.as_view(model=model, serializer=serializer)
    urlpatterns.extend([
        path(f"{resource}/", view, name=resource),
        path(f"{resource}/<uuid:pk>/", view, name=f"{resource}-detail"),
    ])

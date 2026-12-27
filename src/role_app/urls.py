"""Tenant-relative permission and role operations."""

from django.urls import path

from .views.access import AssignmentView, PermissionsView, RolesView

app_name = "role_app"
urlpatterns = [
    path("permissions/", PermissionsView.as_view(), name="permissions"),
    path("roles/", RolesView.as_view(), name="roles"),
    path("roles/<uuid:role_id>/grant/", AssignmentView.as_view(), {"revoke": False}, name="grant"),
    path("roles/<uuid:role_id>/revoke/", AssignmentView.as_view(), {"revoke": True}, name="revoke"),
]

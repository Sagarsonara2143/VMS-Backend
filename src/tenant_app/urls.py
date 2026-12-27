"""Authenticated company directory routes."""

from django.urls import path

from .views.tenant import TenantContextView, TenantListView

app_name = "tenant_app"
urlpatterns = [
    path("", TenantListView.as_view(), name="list"),
    path("<uuid:tenant_id>/context/", TenantContextView.as_view(), name="context"),
]

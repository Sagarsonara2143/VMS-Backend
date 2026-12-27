"""Company registration and directory routes."""

from django.urls import path

from .enums import CompanyAction
from .views.application import ApplicationsView, DecisionView
from .views.registration import CompanyTimeZonesView, RegistrationView, VerifyRegistrationView
from .views.tenant import TenantContextView, TenantListView

app_name = "tenant_app"
urlpatterns = [
    path("time-zones/", CompanyTimeZonesView.as_view(), name="time-zones"),
    path("registration/", RegistrationView.as_view(), name="registration"),
    path("registration/verify/", VerifyRegistrationView.as_view(), name="verify-registration"),
    path("applications/", ApplicationsView.as_view(), name="applications"),
    *[
        path(
            f"applications/<uuid:application_id>/{action.value}/",
            DecisionView.as_view(), {"action": action}, name=action.value,
        )
        for action in (CompanyAction.ACTIVATE, CompanyAction.SUSPEND, CompanyAction.REACTIVATE)
    ],
    path("", TenantListView.as_view(), name="list"),
    path("<uuid:tenant_id>/context/", TenantContextView.as_view(), name="context"),
]

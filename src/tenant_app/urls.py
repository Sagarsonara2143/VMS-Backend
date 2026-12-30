"""Company registration and directory routes."""

from django.urls import path

from .views.invitation import InvitationView
from .enums import CompanyAction
from .views.application import ApplicationsView, DecisionView
from .views.registration import (
    CompanyCodeView, CompanyTimeZonesView, RegistrationView, ResumePaymentView, VerifyRegistrationView,
)
from .views.tenant import TenantContextView, TenantListView

app_name = "tenant_app"
urlpatterns = [
    path("invitations/", InvitationView.as_view(), name="invite-company"),
    path("time-zones/", CompanyTimeZonesView.as_view(), name="time-zones"),
    path("registration/check-code/", CompanyCodeView.as_view(), name="check-company-code"),
    path("registration/resume/", ResumePaymentView.as_view(), name="resume-payment"),
    path("registration/", RegistrationView.as_view(), name="registration"),
    path("registration/verify/", VerifyRegistrationView.as_view(), name="verify-registration"),
    path("applications/", ApplicationsView.as_view(), name="applications"),
    *[
        path(
            f"applications/<uuid:application_id>/{action.value}/",
            DecisionView.as_view(), {"action": action}, name=action.value,
        )
        for action in (CompanyAction.SUSPEND, CompanyAction.REACTIVATE)
    ],
    path("", TenantListView.as_view(), name="list"),
    path("<uuid:tenant_id>/context/", TenantContextView.as_view(), name="context"),
]

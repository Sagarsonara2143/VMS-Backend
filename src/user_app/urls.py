"""Global account endpoints."""

from django.urls import path

from .views.recovery import AcceptInvitationView, ForgotPasswordView, ResetPasswordView, VerifyFactorView
from .views.session import CsrfView, LoginView, LogoutView, ProfileView, RefreshView

app_name = "user_app"
urlpatterns = [
    path("accept-invitation/", AcceptInvitationView.as_view(), name="accept-invitation"),
    path("forgot-password/", ForgotPasswordView.as_view(), name="forgot-password"),
    path("reset-password/", ResetPasswordView.as_view(), name="reset-password"),
    path("mfa/verify/", VerifyFactorView.as_view(), name="verify-factor"),
    path("csrf/", CsrfView.as_view(), name="csrf"),
    path("login/", LoginView.as_view(), name="login"),
    path("refresh/", RefreshView.as_view(), name="refresh"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("me/", ProfileView.as_view(), name="me"),
]

"""Versioned backend routes."""

from django.conf import settings
from django.urls import include, path

from . import health

handler400 = "common.exceptions.handler.bad_request"
handler403 = "common.exceptions.handler.forbidden"
handler404 = "common.exceptions.handler.not_found"
handler500 = "common.exceptions.handler.server_error"

urlpatterns = [
    path("health/live/", health.live, name="health-live"),
    path("health/ready/", health.ready, name="health-ready"),
]

if settings.BROWSER_AUTH_ENABLED:
    urlpatterns.append(path("api/v1/auth/", include("src.user_app.urls")))
    urlpatterns.append(path("api/v1/billing/", include("src.billing_app.urls")))
    urlpatterns.append(path("api/v1/tenants/", include("src.tenant_app.urls")))
    urlpatterns.append(path("api/v1/tenants/<uuid:tenant_id>/", include("src.role_app.urls")))
    urlpatterns.append(path("api/v1/tenants/<uuid:tenant_id>/", include("src.organization_app.urls")))
    urlpatterns.append(path("api/v1/tenants/<uuid:tenant_id>/", include("src.gate_app.urls")))
    urlpatterns.append(path("api/v1/tenants/<uuid:tenant_id>/", include("src.visitor_app.urls")))
    urlpatterns.append(path("api/v1/public/", include("src.visitor_app.public_urls")))
    from src.gate_app.views.security import ResolveGateRegistrationView

    urlpatterns.append(path("api/v1/public/gates/resolve/", ResolveGateRegistrationView.as_view()))

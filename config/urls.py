"""Versioned backend routes."""

from django.conf import settings
from django.urls import include, path

from . import health

handler500 = "common.exceptions.handler.server_error"

urlpatterns = [
    path("health/live/", health.live, name="health-live"),
    path("health/ready/", health.ready, name="health-ready"),
]

if settings.BROWSER_AUTH_ENABLED:
    urlpatterns.append(path("api/v1/auth/", include("src.user_app.urls")))

"""Platform billing endpoints."""

from django.urls import path

from .views.catalog import PlansView
from .views.subscription import SubscriptionView

app_name = "billing_app"
urlpatterns = [
    path("plans/", PlansView.as_view(), name="plans"),
    path("subscriptions/<uuid:application_id>/", SubscriptionView.as_view(), name="subscription"),
]

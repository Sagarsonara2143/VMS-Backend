"""Platform billing endpoints."""

from django.urls import path

from .views.catalog import PlanRevisionView, PlansView
from .views.payments import CheckoutView, CustomerCheckoutView, OffersView, PortalView, StripeWebhookView
from .views.subscription import SubscriptionView

app_name = "billing_app"
urlpatterns = [
    path("offers/", OffersView.as_view(), name="offers"),
    path("checkout/", CustomerCheckoutView.as_view(), name="customer-checkout"),
    path("plans/<uuid:plan_id>/", PlanRevisionView.as_view(), name="plan-revision"),
    path("checkout/<uuid:application_id>/", CheckoutView.as_view(), name="checkout"),
    path("portal/", PortalView.as_view(), name="portal"),
    path("webhooks/stripe/", StripeWebhookView.as_view(), name="stripe-webhook"),
    path("plans/", PlansView.as_view(), name="plans"),
    path("subscriptions/<uuid:application_id>/", SubscriptionView.as_view(), name="subscription"),
]

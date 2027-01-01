from django.urls import path

from .views.registration import (
    FormView, HostLookupView, InductionAttemptView, InductionProgressView, InductionStartView,
    PublicVisitView, UploadView,
)

urlpatterns = [
    path("registration/form/", FormView.as_view()),
    path("registration/host/", HostLookupView.as_view()),
    path("registration/submit/", PublicVisitView.as_view()),
    path("registration/upload/", UploadView.as_view()),
    path("induction/start/", InductionStartView.as_view()),
    path("induction/progress/", InductionProgressView.as_view()),
    path("induction/attempt/", InductionAttemptView.as_view()),
]

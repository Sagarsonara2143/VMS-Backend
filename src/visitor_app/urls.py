from django.urls import path

from src.organization_app.serializers.masters import MasterSerializer
from src.organization_app.views.masters import MasterView
from src.induction_app.models import InductionContent
from .models import RegistrationPolicy, VisitorType
from .views.registration import (
    AssistedInductionAttemptView, AssistedInductionProgressView, AssistedInductionStartView,
    AssistedVisitView, ConfigurationStateView, ContentView, NoticeView, PolicyView, PrivateDownloadView,
)

app_name = "visitor_app"
urlpatterns = [
    path("visitor-types/", MasterView.as_view(model=VisitorType, serializer=MasterSerializer)),
    path("visitor-types/<uuid:pk>/", MasterView.as_view(model=VisitorType, serializer=MasterSerializer)),
    path("privacy-notices/", NoticeView.as_view()),
    path("registration-policies/", PolicyView.as_view()),
    path("registration-policies/<uuid:pk>/", ConfigurationStateView.as_view(model=RegistrationPolicy)),
    path("induction-content/", ContentView.as_view()),
    path("induction-content/<uuid:pk>/", ConfigurationStateView.as_view(model=InductionContent)),
    path("visits/", AssistedVisitView.as_view()),
    path("induction/start/", AssistedInductionStartView.as_view()),
    path("induction/progress/", AssistedInductionProgressView.as_view()),
    path("induction/attempt/", AssistedInductionAttemptView.as_view()),
    path("registration-uploads/<uuid:upload_id>/", PrivateDownloadView.as_view()),
]

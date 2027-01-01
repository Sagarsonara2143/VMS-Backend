"""HTTP adapters for versioned registration configuration and visitor intake."""

from django.http import FileResponse
from rest_framework.exceptions import APIException, NotFound, PermissionDenied
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.utils.urls import replace_query_param

from src.gate_app.exception import GateReferenceUnavailable
from src.induction_app.serializers.content import AttemptInput, ContentInput, ProgressInput, StartInput
from src.induction_app.services import induction
from src.induction_app.models import InductionContent
from src.privacy_app.models import PrivacyNotice
from src.organization_app.views.masters import MasterEndpoint
from src.role_app.exception import RoleAccessDenied, RoleTargetUnavailable
from src.tenant_app.exception import IsolationUnavailableError
from src.tenant_app.serializers.tenant import TenantPageSerializer
from src.user_app.views.session import BrowserEndpoint
from ..exception import RegistrationConflict
from ..models import RegistrationPolicy
from ..serializers.registration import (
    AssistedRegistrationInput, EnabledInput, GateFormInput, HostLookupInput, NoticeInput, PolicyInput,
    PublicRegistrationInput, UploadInput,
)
from ..services import registration, uploads


def _error(exc):
    if isinstance(exc, (RoleTargetUnavailable, GateReferenceUnavailable)):
        return NotFound()
    if isinstance(exc, RoleAccessDenied):
        return PermissionDenied()
    if isinstance(exc, (RegistrationConflict, IsolationUnavailableError)):
        error = APIException("Registration configuration changed or is unavailable. Please start again." if
                             isinstance(exc, RegistrationConflict) else "Service unavailable.")
        error.status_code = 409 if isinstance(exc, RegistrationConflict) else 503
        return error
    return exc


def _input(serializer, request):
    form = serializer(data=request.data)
    form.is_valid(raise_exception=True)
    return dict(form.validated_data)


class RegistrationEndpoint(MasterEndpoint):
    def handle_exception(self, exc):
        return super().handle_exception(_error(exc))


class ConfigurationView(RegistrationEndpoint):
    model = None
    fields = ()

    def get(self, request, tenant_id):
        form = TenantPageSerializer(data=request.query_params)
        form.is_valid(raise_exception=True)
        page = form.validated_data["page"]
        count, rows = registration.list_configuration(self.actor(request), self.model, self.fields, page)
        return Response({"count": count, "results": rows,
                         "next": replace_query_param(request.path, "page", page + 1) if count > page * 25 else None,
                         "previous": replace_query_param(request.path, "page", page - 1) if page > 1 else None})


class NoticeView(ConfigurationView):
    model = PrivacyNotice
    fields = ("id", "version", "translations", "consent_required", "approved")

    def post(self, request, tenant_id):
        row = registration.create_notice(self.actor(request), _input(NoticeInput, request))
        return Response({"id": str(row.pk), "version": row.version, "approved": row.approved}, status=201)


class PolicyView(ConfigurationView):
    model = RegistrationPolicy
    fields = ("id", "branch_id", "visitor_type_id", "notice_id", "version", "fields", "upload_limits", "host_required",
              "induction_required", "mobile_otp_required", "approved", "enabled")

    def post(self, request, tenant_id):
        row = registration.create_policy(self.actor(request), _input(PolicyInput, request))
        return Response({"id": str(row.pk), "version": row.version, "approved": row.approved}, status=201)


class ContentView(ConfigurationView):
    model = InductionContent
    fields = ("id", "branch_id", "visitor_type_id", "version", "translations", "duration_seconds", "pass_mark",
              "max_attempts", "approved", "enabled")

    def post(self, request, tenant_id):
        row = induction.create_content(self.actor(request), _input(ContentInput, request))
        return Response({"id": str(row.pk), "version": row.version, "approved": row.approved}, status=201)


class ConfigurationStateView(RegistrationEndpoint):
    model = None

    def patch(self, request, tenant_id, pk):
        registration.set_enabled(self.actor(request), self.model, pk, **_input(EnabledInput, request))
        return Response({})


class AssistedVisitView(RegistrationEndpoint):
    def post(self, request, tenant_id):
        data = _input(AssistedRegistrationInput, request)
        mode, gate_id = data.pop("mode"), data.pop("gate_id")
        return Response(registration.assisted_register(self.actor(request), gate_id, mode, data))


class PrivateDownloadView(RegistrationEndpoint):
    def get(self, request, tenant_id, upload_id):
        file, mime, name = uploads.download(self.actor(request), upload_id)
        response = FileResponse(file, content_type=mime, as_attachment=True, filename=name)
        response["X-Content-Type-Options"] = "nosniff"
        response["Cache-Control"] = "no-store"
        return response


class AssistedInductionStartView(RegistrationEndpoint):
    def post(self, request, tenant_id):
        return Response(induction.start(**_input(StartInput, request), actor=self.actor(request)))


class AssistedInductionProgressView(RegistrationEndpoint):
    def post(self, request, tenant_id):
        return Response(induction.update_progress(**_input(ProgressInput, request), actor=self.actor(request)))


class AssistedInductionAttemptView(RegistrationEndpoint):
    def post(self, request, tenant_id):
        return Response(induction.submit_attempt(**_input(AttemptInput, request), actor=self.actor(request),
                                                  request_id=request.request_id))


class PublicEndpoint(BrowserEndpoint):
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "gate_registration"

    def handle_exception(self, exc):
        return super().handle_exception(_error(exc))


class FormView(PublicEndpoint):
    def post(self, request):
        return Response(registration.form_for(**_input(GateFormInput, request)))


class HostLookupView(PublicEndpoint):
    def post(self, request):
        return Response(registration.host_lookup(**_input(HostLookupInput, request)))


class PublicVisitView(PublicEndpoint):
    def post(self, request):
        data = _input(PublicRegistrationInput, request)
        token = data.pop("token")
        return Response(registration.public_register(token, data, request.request_id))


class UploadView(PublicEndpoint):
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        return Response(uploads.upload(**_input(UploadInput, request), request_id=request.request_id), status=201)


class InductionStartView(PublicEndpoint):
    def post(self, request):
        return Response(induction.start(**_input(StartInput, request)))


class InductionProgressView(PublicEndpoint):
    def post(self, request):
        return Response(induction.update_progress(**_input(ProgressInput, request)))


class InductionAttemptView(PublicEndpoint):
    def post(self, request):
        return Response(induction.submit_attempt(**_input(AttemptInput, request), request_id=request.request_id))

"""HTTP adapters for browser login and session management."""

import logging

from django.conf import settings
from django.middleware.csrf import get_token, rotate_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from rest_framework.authentication import SessionAuthentication as CsrfCheck
from rest_framework.exceptions import AuthenticationFailed
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from common.responses import failure
from src.billing_app.permissions import can_manage_billing
from src.tenant_app.permissions import can_manage_companies

from ..constants import REFRESH_COOKIE, REFRESH_PATH
from ..exception import FactorUnavailable, SessionDenied
from ..services.factor import Challenge
from ..serializers import LoginSerializer
from ..serializers.login import RefreshInput
from ..services import session

logger = logging.getLogger(__name__)


def _issued(pair: session.Credentials) -> Response:
    response = Response({"access": pair.access, "refresh": pair.refresh})
    response.set_cookie(
        REFRESH_COOKIE, pair.refresh, max_age=pair.max_age, path=REFRESH_PATH,
        httponly=True, secure=settings.SESSION_COOKIE_SECURE, samesite="Strict",
    )
    return response


@method_decorator(never_cache, name="dispatch")
class BrowserEndpoint(APIView):
    """Require CSRF even before a user has authenticated."""

    permission_classes = [AllowAny]
    authentication_classes = []

    def initial(self, request: Request, *args, **kwargs) -> None:
        if request.method == "POST":
            CsrfCheck().enforce_csrf(request)
        super().initial(request, *args, **kwargs)

    def get_authenticate_header(self, request: Request) -> str:
        return "Bearer"

    def handle_exception(self, exc: Exception) -> Response:
        if isinstance(exc, FactorUnavailable):
            logger.error("MFA unavailable request_id=%s", self.request.request_id)
            return Response(failure(
                503, self.request.request_id, code="factor_unavailable",
                message="Authenticator unavailable.",
            ), status=503)
        if isinstance(exc, SessionDenied):
            logger.info("Session denied request_id=%s", self.request.request_id)
            exc = AuthenticationFailed()
        return super().handle_exception(exc)


class CsrfView(BrowserEndpoint):
    def get(self, request: Request) -> Response:
        return Response({"csrf": get_token(request)})


class LoginView(BrowserEndpoint):
    throttle_classes = [AnonRateThrottle]

    def post(self, request: Request) -> Response:
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        pair = session.login(**serializer.validated_data)
        if isinstance(pair, Challenge):
            data = {"challenge": str(pair.challenge)}
            if pair.setup_key:
                data["setup_key"] = pair.setup_key
            return Response(data, status=202)
        return issue_response(request, pair)


def issue_response(request: Request, pair: session.Credentials) -> Response:
    """Rotate browser state only after completing authentication."""
    rotate_token(request._request)
    logger.info("Session started request_id=%s", request.request_id)
    return _issued(pair)


def _refresh_input(request: Request) -> str:
    """Use the browser cookie or an explicit token, never ambiguous credentials."""
    form = RefreshInput(data=request.data)
    form.is_valid(raise_exception=True)
    cookie = request.COOKIES.get(REFRESH_COOKIE, "")
    supplied = form.validated_data.get("refresh", "")
    if cookie and supplied and cookie != supplied:
        raise SessionDenied
    return cookie or supplied


class RefreshView(BrowserEndpoint):
    def post(self, request: Request) -> Response:
        return _issued(session.rotate(_refresh_input(request)))


class LogoutView(BrowserEndpoint):
    def post(self, request: Request) -> Response:
        session.logout(_refresh_input(request))
        response = Response({})
        response.delete_cookie(REFRESH_COOKIE, path=REFRESH_PATH, samesite="Strict")
        logger.info("Logout request_id=%s", request.request_id)
        return response


@method_decorator(never_cache, name="dispatch")
class ProfileView(APIView):
    def get(self, request: Request) -> Response:
        return Response({
            "email": request.user.email,
            "can_manage_companies": can_manage_companies(request.user),
            "can_manage_billing": can_manage_billing(request.user),
        })

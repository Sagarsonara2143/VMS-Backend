"""Provider-only onboarding invitation delivery."""

from django.conf import settings
from django.core.cache import cache
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import APIException, PermissionDenied, Throttled
from rest_framework.response import Response

from common.mail import send_notification
from ..serializers.invitation import InvitationInput
from ..permissions import can_manage_companies
from .tenant import DirectoryView


class InvitationView(DirectoryView):
    def post(self, request):
        if not can_manage_companies(request.user):
            raise PermissionDenied()
        form = InvitationInput(data=request.data)
        form.is_valid(raise_exception=True)
        fields = form.validated_data
        email = fields["admin_email"].lower()
        key = "company-invite:" + salted_hmac("company-invite", email).hexdigest()
        if not cache.add(key, True, timeout=60):
            raise Throttled(wait=60)
        delivered = send_notification(
            recipient=email,
            subject="Invitation to register your VMS company",
            heading=f"You're invited to register {fields['name']}",
            introduction=f"Your VMS platform administrator invited {fields['name']}. "
                         f"Use company code {fields['code']} and this email address to complete registration.",
            guidance="Complete your company details and verify your email. "
                     "You can then choose a subscription and activate your workspace.",
            link=f"{settings.FRONTEND_ORIGIN}/register",
            action="Register your company",
        )
        if not delivered:
            cache.delete(key)
            error = APIException("Invitation email is unavailable. Please try again later.")
            error.status_code = 503
            raise error
        return Response({"accepted": True}, status=202)

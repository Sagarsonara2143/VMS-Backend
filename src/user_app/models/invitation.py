"""Account setup eligibility limited to newly invited identities."""

from django.conf import settings
from django.db import models


class AccountInvitation(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, primary_key=True, on_delete=models.CASCADE)
    created_at = models.DateTimeField(auto_now_add=True)
    accepted_at = models.DateTimeField(null=True)

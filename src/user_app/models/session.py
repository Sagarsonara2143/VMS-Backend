"""Revocable global login sessions without stored bearer tokens."""

import uuid

from django.conf import settings
from django.db import models


class LoginSession(models.Model):
    """Track the current refresh identifier and absolute session deadline."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    mfa_verified = models.BooleanField(default=False)
    refresh_id = models.CharField(max_length=64)
    password_stamp = models.CharField(max_length=128)
    created_at = models.DateTimeField(auto_now_add=True)
    expires_at = models.DateTimeField(db_index=True)
    revoked_at = models.DateTimeField(null=True)

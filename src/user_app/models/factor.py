"""One TOTP factor per global identity."""

from django.conf import settings
from django.db import models


class Authenticator(models.Model):
    """Pending and verified enrollment with one outstanding login challenge."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    encrypted_secret = models.BinaryField()
    is_enabled = models.BooleanField(default=False)
    last_step = models.BigIntegerField(default=-1)
    challenge = models.UUIDField(null=True, unique=True)
    expires_at = models.DateTimeField(null=True)
    attempts = models.PositiveSmallIntegerField(default=0)


class RecoveryCode(models.Model):
    """Only high-entropy recovery code digests are persisted."""

    factor = models.ForeignKey(Authenticator, on_delete=models.CASCADE)
    digest = models.CharField(max_length=64, unique=True)

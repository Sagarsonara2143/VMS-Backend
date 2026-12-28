"""Explicit billing grants. Platform review alone does not confer billing rights."""

from django.conf import settings

from src.user_app.models import User


def can_manage_billing(actor: User) -> bool:
    return settings.BILLING_ENABLED and actor.is_active and actor.is_staff and (
        actor.is_superuser or actor.user_permissions.filter(
            content_type__app_label="billing_app", content_type__model="plan",
            codename="manage_billing",
        ).exists()
    )

"""Provider authorization is independent of company and staff role names."""

from src.user_app.models import User


def can_manage_companies(actor: User) -> bool:
    """Require an explicit individual grant, even for a Django superuser."""
    return actor.is_active and actor.is_staff and actor.user_permissions.filter(
        content_type__app_label="tenant_app",
        content_type__model="companyapplication",
        codename="manage_companies",
    ).exists()

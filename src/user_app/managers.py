"""Account creation and lookup by global email address."""

from typing import TYPE_CHECKING

from django.contrib.auth.base_user import BaseUserManager

if TYPE_CHECKING:
    from .models import User


class UserManager(BaseUserManager):
    """Use the same identifier for account creation and authentication."""

    @classmethod
    def normalize_email(cls, email: str | None) -> str:
        """Treat both parts of the address as case insensitive in VMS."""
        return (email or "").strip().lower()

    def get_by_natural_key(self, username: str) -> "User":
        return self.get(email=self.normalize_email(username))

    async def aget_by_natural_key(self, username: str) -> "User":
        return await self.aget(email=self.normalize_email(username))

    def create_user(
        self, email: str, password: str | None = None, **extra_fields: object
    ) -> "User":
        """Create a global identity without granting any tenant membership."""
        user = self.model(email=self.normalize_email(email), **extra_fields)
        user.set_password(password)
        user.full_clean(validate_unique=False, validate_constraints=False)
        user.save(using=self._db)
        return user

    def create_superuser(
        self, email: str, password: str | None = None, **extra_fields: object
    ) -> "User":
        """Require both Django administrator flags for a superuser."""
        for field in ("is_staff", "is_superuser"):
            if extra_fields.setdefault(field, True) is not True:
                raise ValueError(f"Superuser must have {field}=True.")
        return self.create_user(email, password, **extra_fields)

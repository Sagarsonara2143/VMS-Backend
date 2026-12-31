"""Real companies for PostgreSQL isolation tests, created through the production services.

Subclass CompanyTestCase and use self.first and self.second. Only Stripe is replaced.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from decimal import Decimal
from unittest.mock import patch
from uuid import UUID

from django.db import connection, transaction
from django.test import TransactionTestCase, override_settings
from rest_framework.test import APIClient

from src.billing_app.models import Plan, StripeCheckout
from src.billing_app.services.catalog import create_plan
from src.billing_app.services.checkout import customer_checkout
from src.billing_app.services.webhooks import reconcile
from src.billing_app.tests.samples import completed_event, paid_session
from src.role_app.models import Assignment, Role, RolePermission
from src.role_app.services.access import Actor
from src.user_app.models import User

from ..models import CompanyApplication, Membership
from ..services.onboarding import submit_verified
from ..services.registration import payment_token

REQUEST_ID = "isolation-test"


@dataclass(frozen=True)
class Company:
    tenant_id: UUID
    application_id: UUID
    order_id: UUID
    admin: User

    @property
    def actor(self) -> Actor:
        return Actor(self.admin.pk, self.tenant_id, REQUEST_ID)


@contextmanager
def scope(**values: object) -> Iterator[None]:
    """Set only the given vms.* values, so a test can probe one policy without a service."""
    with transaction.atomic(), connection.cursor() as cursor:
        for name, value in values.items():
            cursor.execute("SELECT set_config(%s, %s, true)", [f"vms.{name}", str(value)])
        yield


def application_fields(code: str) -> dict:
    email = f"admin@{code}.example.com"
    return {
        "name": f"Company {code}", "legal_name": f"Company {code} Ltd", "code": code,
        "industry": "Testing", "address": "1 Test Street", "city": "Testville", "state": "Test",
        "postcode": "00000", "country": "Testland", "contact_name": "Test Contact",
        "contact_email": email, "contact_phone": "+10000000000", "admin_email": email,
        "timezone": "UTC", "date_format": "YYYY-MM-DD",
    }


@override_settings(STRIPE_ENABLED=True, BILLING_ENABLED=True)
class CompanyTestCase(TransactionTestCase):
    """Two active companies on a non-bypass role. Services need real, unnested transactions."""

    def setUp(self) -> None:
        with connection.cursor() as cursor:
            cursor.execute("SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname = current_user")
            self.assertFalse(cursor.fetchone()[0], "Use an isolated role without BYPASSRLS")
        self.provider = User.objects.create_user(
            "provider@example.com", None, is_staff=True, is_superuser=True
        )
        self.plan: Plan = create_plan(actor=self.provider, request_id=REQUEST_ID, fields={
            "code": "standard", "name": "Standard", "price": Decimal("19.99"), "currency": "USD",
            "cycle": "monthly", "is_visible": True, "branch_limit": 3, "employee_limit": 3, "gate_limit": 3,
            "monthly_visit_limit": 100, "visitors": True, "appointments": True, "reports": True,
        })
        self.first = self.company("first")
        self.second = self.company("second")

    def apply(self, code: str) -> CompanyApplication:
        return submit_verified(fields=application_fields(code), request_id=REQUEST_ID)

    def order(self, application: CompanyApplication, code: str) -> StripeCheckout:
        gateway = "src.billing_app.services.checkout.stripe_gateway."
        with (patch(gateway + "checkout_session", return_value={"id": f"cs_test_{code}"}),
              patch(gateway + "checkout_url", return_value="https://checkout.stripe.com/test")):
            customer_checkout(
                payment_token=payment_token(application), plan_id=self.plan.pk, request_id=REQUEST_ID
            )
        with scope(onboarding="provider"):
            return StripeCheckout.objects.get(application=application)

    def settle(self, order: StripeCheckout, *, event_id: str, session: dict | None = None) -> None:
        with patch("src.billing_app.services.webhooks.retrieve_session",
                   return_value=session or paid_session(order)):
            reconcile(completed_event(order, event_id))

    def company(self, code: str) -> Company:
        application = self.apply(code)
        order = self.order(application, code)
        self.settle(order, event_id=f"evt_{code}")
        with scope(onboarding="provider"):
            application = CompanyApplication.objects.select_related("applicant").get(pk=application.pk)
        self.assertIsNotNone(application.tenant_id, "Settlement did not activate the company")
        return Company(application.tenant_id, application.pk, order.pk, application.applicant)

    def member(self, company: Company, name: str, *permissions: str) -> Actor:
        """Add an active member who holds exactly the given permissions through one custom role."""
        user = User.objects.create_user(f"{name}@example.com", None)
        with scope(actor_id=self.provider.pk, tenant_id=company.tenant_id, onboarding="provider"):
            Membership.objects.create(tenant_id=company.tenant_id, user=user)
            if permissions:
                role = Role.objects.create(tenant_id=company.tenant_id, name=f"Role {name}")
                RolePermission.objects.bulk_create([RolePermission(role=role, code=code) for code in permissions])
                Assignment.objects.create(tenant_id=company.tenant_id, user=user, role=role)
        return Actor(user.pk, company.tenant_id, REQUEST_ID)

    def api(self, method: str, actor: Actor, path: str, body: dict | None = None, *, tenant_id: UUID | None = None):
        """Call a company route as one user. Pass tenant_id to request a different company."""
        client = APIClient()
        client.force_authenticate(User.objects.get(pk=actor.user_id))
        url = f"/api/v1/tenants/{tenant_id or actor.tenant_id}/{path}"
        return getattr(client, method)(url, body, format="json" if method != "get" else None)

    def assertStatus(self, response, status: int) -> None:
        """Check the status and the standard response envelope together."""
        self.assertEqual(response.status_code, status, response.content)
        body = response.json()
        self.assertEqual(set(body), {"success", "message", "data"})
        self.assertIs(body["success"], status < 400)

"""Visit-purpose API behavior without a database; isolation has separate PostgreSQL tests."""

from contextlib import nullcontext
from unittest.mock import patch
from uuid import uuid4

from django.test import SimpleTestCase
from rest_framework.test import APIClient

from src.role_app.enums import Permission
from src.role_app.exception import RoleTargetUnavailable
from src.role_app.services.access import Actor
from src.user_app.models import User
from src.tenant_app.exception import IsolationUnavailableError

from ..exception import MasterConflict
from ..models import VisitPurpose
from ..serializers.masters import VisitPurposeSerializer
from ..services import masters

SERVICE = "src.organization_app.services.masters."


class VisitPurposeTests(SimpleTestCase):
    def setUp(self):
        self.user = User(email="purpose-admin@example.org")
        self.actor = Actor(self.user.pk, uuid4(), "purpose-test")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)
        self.base = f"/api/v1/tenants/{self.actor.tenant_id}/visit-purposes/"
        self.fields = {"name": "Business meeting", "code": "MEETING", "description": "Meet an employee."}

    def test_anonymous_requests_are_denied(self):
        self.assertEqual(APIClient().get(self.base).status_code, 401)
        self.assertEqual(APIClient().post(self.base, self.fields, format="json").status_code, 401)

    def test_create_uses_verified_company_and_explicit_fields(self):
        with patch(SERVICE + "save_master", return_value=VisitPurpose(**self.fields)) as save:
            response = self.client.post(self.base, self.fields, format="json")
        self.assertEqual(response.status_code, 201)
        self.assertEqual(set(response.json()), {"success", "message", "data"})
        self.assertEqual(response.json()["data"]["description"], self.fields["description"])
        self.assertNotIn("tenant_id", response.json()["data"])
        self.assertEqual(save.call_args.args[0].tenant_id, self.actor.tenant_id)
        self.assertIs(save.call_args.args[1], VisitPurpose)

    def test_partial_update_preserves_omitted_fields(self):
        row = VisitPurpose(**self.fields)
        with patch(SERVICE + "save_master", return_value=row) as save:
            response = self.client.patch(self.base + str(row.pk) + "/", {"description": ""}, format="json")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(save.call_args.args[2], {"description": ""})

    def test_invalid_and_privileged_fields_are_rejected(self):
        for extra in (
            {"tenant_id": str(uuid4())}, {"id": str(uuid4())}, {"description": "x" * 501},
            {"name": ""}, {"code": "invalid code"}, {"branch_id": str(uuid4())},
        ):
            with self.subTest(extra=tuple(extra)):
                response = self.client.post(self.base, self.fields | extra, format="json")
                self.assertEqual(response.status_code, 400)
        self.assertFalse(VisitPurposeSerializer(data={}, partial=True).is_valid())

    def test_description_is_optional(self):
        form = VisitPurposeSerializer(data={"name": "Delivery", "code": "DELIVERY"})
        self.assertTrue(form.is_valid(), form.errors)

    def test_list_is_paginated_and_filters_pass_to_scoped_service(self):
        with patch(SERVICE + "read", return_value=(0, [], None)) as read:
            response = self.client.get(self.base + "?search=meeting&active=true&page=2")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["data"]["results"], [])
        self.assertEqual(read.call_args.args[2], {"search": "meeting", "active": True, "page": 2})

    def test_branch_operator_cannot_create_or_change_purposes(self):
        with patch(SERVICE + "master_scope", return_value=nullcontext({Permission.BRANCH})):
            self.assertEqual(self.client.post(self.base, self.fields, format="json").status_code, 403)
            self.assertEqual(self.client.patch(self.base + str(uuid4()) + "/", {"name": "Changed"},
                                              format="json").status_code, 403)

    def test_other_company_and_missing_record_have_same_response(self):
        with patch(SERVICE + "read", side_effect=RoleTargetUnavailable):
            self.assertEqual(self.client.get(self.base + str(uuid4()) + "/").status_code, 404)

    def test_duplicate_code_keeps_conflict_response(self):
        with patch(SERVICE + "save_master", side_effect=MasterConflict):
            self.assertEqual(self.client.post(self.base, self.fields, format="json").status_code, 409)

    def test_delete_deactivates_instead_of_removing(self):
        target = uuid4()
        with patch(SERVICE + "save_master") as save:
            response = self.client.delete(self.base + str(target) + "/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(save.call_args.args[2:], ({"is_active": False}, target))

    def test_resource_rls_check_is_limited_to_the_new_resource(self):
        for resource in (None, VisitPurpose):
            with (
                self.subTest(resource=resource),
                patch(SERVICE + "authorized", return_value=nullcontext({Permission.ORGANIZATION})),
                patch(SERVICE + "connection") as database,
            ):
                cursor = database.cursor.return_value.__enter__.return_value
                cursor.fetchone.return_value = (True,)
                with masters.master_scope(self.actor, resource=resource):
                    tables = cursor.execute.call_args.args[1][0]
                self.assertEqual(VisitPurpose._meta.db_table in tables, resource is VisitPurpose)

    def test_missing_or_disabled_purpose_rls_fails_closed(self):
        with (
            patch(SERVICE + "authorized", return_value=nullcontext({Permission.ORGANIZATION})),
            patch(SERVICE + "connection") as database,
        ):
            database.cursor.return_value.__enter__.return_value.fetchone.return_value = (False,)
            with self.assertRaises(IsolationUnavailableError), masters.master_scope(self.actor, resource=VisitPurpose):
                self.fail("An unprotected purpose table must not be queried.")

"""Registration and induction integration with two companies and forced PostgreSQL RLS."""

from datetime import timedelta
from tempfile import TemporaryDirectory
from unittest.mock import patch
from uuid import uuid4

from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import DatabaseError
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from src.gate_app.models import Gate
from src.gate_app.services.security import rotate_registration
from src.gate_app.services.security import change_guard
from src.induction_app.models import InductionProgress
from src.induction_app.services.induction import require_current_completion
from src.organization_app.models import Branch, Employee, VisitPurpose
from src.organization_app.services.masters import branch_access, save_master
from src.user_app.models import User
from src.role_app.enums import Permission
from src.tenant_app.tests.companies import CompanyTestCase, scope
from ..exception import RegistrationConflict
from ..models import ConsentEvidence, RegistrationPolicy, RegistrationUpload, Visit, VisitorType


class RegistrationTests(CompanyTestCase):
    def setUp(self):
        super().setUp()
        self.branch = save_master(self.first.actor, Branch, {
            "name": "Main", "code": "MAIN", "kind": "office", "address": "Synthetic address",
        }, None)
        self.gate = save_master(self.first.actor, Gate, {
            "name": "Main gate", "code": "G1", "kind": "main", "direction": "both", "branch_id": self.branch.pk,
        }, None)
        self.kind = save_master(self.first.actor, VisitorType, {"name": "Guest", "code": "GUEST"}, None)
        self.purpose = save_master(self.first.actor, VisitPurpose, {"name": "Meeting", "code": "MEET"}, None)
        self.notice = self.api("post", self.first.actor, "privacy-notices/", {
            "version": 1, "translations": {"en": "Synthetic development notice", "hi": "Synthetic Hindi notice"},
        }).json()["data"]["id"]
        self.policy_data = {"branch_id": str(self.branch.pk), "visitor_type_id": str(self.kind.pk),
                            "notice_id": self.notice, "version": 1, "host_required": False,
                            "fields": {"email": "optional"}, "induction_required": True}
        result = self.api("post", self.first.actor, "registration-policies/", self.policy_data)
        self.assertStatus(result, 201)
        self.policy = result.json()["data"]["id"]
        self.token = rotate_registration(self.first.actor, self.gate.pk)["token"]
        self.client = APIClient()
        self.data = {"token": self.token, "request_key": str(uuid4()), "policy_id": self.policy,
                     "purpose_id": str(self.purpose.pk), "full_name": "Synthetic Visitor",
                     "visit_date": str(timezone.localdate()), "details": {}, "language": "en", "consent": True}

    def public(self, path, data):
        return self.client.post("/api/v1/public/" + path, data, format="json")

    def register(self):
        response = self.public("registration/submit/", self.data)
        self.assertStatus(response, 200)
        self.assertTrue(response.json()["data"]["created"])
        return response.json()["data"]

    def content(self, version=1):
        translation = {"video_url": "https://example.com/synthetic-safety.mp4",
                       "acknowledgement": "Synthetic development acknowledgement",
                       "questions": [{"prompt": f"Synthetic question {i}", "options": ["Yes", "No"], "answer": 0}
                                     for i in range(5)]}
        response = self.api("post", self.first.actor, "induction-content/", {
            "branch_id": str(self.branch.pk), "visitor_type_id": str(self.kind.pk), "version": version,
            "translations": {"en": translation}, "duration_seconds": 180,
        })
        self.assertStatus(response, 201)
        return response.json()["data"]

    def begin(self, receipt):
        response = self.public("induction/start/", {"receipt": receipt, "language": "en"})
        self.assertStatus(response, 200)
        return response.json()["data"]

    def finish_video(self, receipt, progress_id):
        with scope(tenant_id=self.first.tenant_id):
            InductionProgress.objects.filter(pk=progress_id).update(started_at=timezone.now() - timedelta(seconds=181))
        response = self.public("induction/progress/", {"receipt": receipt, "progress_id": progress_id, "seconds": 180})
        self.assertStatus(response, 200)

    def test_public_form_has_notice_versions_and_no_private_host_directory(self):
        response = self.public("registration/form/", {"token": self.token})
        self.assertStatus(response, 200)
        data = response.json()["data"]
        self.assertEqual(set(data), {"visitor_types", "purposes"})
        self.assertEqual(data["visitor_types"][0]["notice_version"], 1)
        self.assertNotIn("hosts", data)

    def test_registration_is_idempotent_and_consent_is_atomic(self):
        first = self.register()
        second = self.public("registration/submit/", self.data)
        self.assertStatus(second, 200)
        self.assertFalse(second.json()["data"]["created"])
        self.assertEqual(first["receipt"], second.json()["data"]["receipt"])
        with scope(tenant_id=self.first.tenant_id):
            self.assertEqual(Visit.objects.count(), 1)
            self.assertEqual(ConsentEvidence.objects.count(), 1)
            self.assertTrue(ConsentEvidence.objects.get().accepted)
        self.data["full_name"] = "Different person"
        self.assertStatus(self.public("registration/submit/", self.data), 409)

    def test_consent_refusal_does_not_store_visitor_data(self):
        self.data["consent"] = False
        response = self.public("registration/submit/", self.data)
        self.assertStatus(response, 200)
        self.assertEqual(response.json()["data"]["state"], "consent_refused")
        with scope(tenant_id=self.first.tenant_id):
            self.assertFalse(Visit.objects.exists())
            self.assertFalse(ConsentEvidence.objects.exists())

    def test_foreign_policy_and_unknown_fields_are_rejected(self):
        self.data["tenant_id"] = str(self.second.tenant_id)
        self.assertStatus(self.public("registration/submit/", self.data), 400)
        self.data.pop("tenant_id")
        self.data["policy_id"] = str(uuid4())
        self.assertStatus(self.public("registration/submit/", self.data), 409)

    def test_required_and_disabled_fields_are_validated_server_side(self):
        policy = {**self.policy_data, "version": 2, "fields": {"company": "required"}}
        result = self.api("post", self.first.actor, "registration-policies/", policy)
        self.assertStatus(result, 201)
        self.data["policy_id"] = result.json()["data"]["id"]
        self.assertStatus(self.public("registration/submit/", self.data), 400)
        self.data["details"] = {"company": "Synthetic", "email": "visitor@example.com"}
        self.assertStatus(self.public("registration/submit/", self.data), 400)
        self.data["details"].pop("email")
        self.register()

    @override_settings(REGISTRATION_REQUIRES_APPROVAL=True)
    def test_unapproved_configuration_is_not_activated_in_production(self):
        response = self.public("registration/form/", {"token": self.token})
        self.assertStatus(response, 200)
        self.assertEqual(response.json()["data"]["visitor_types"], [])
        self.assertStatus(self.public("registration/submit/", self.data), 409)

    def test_stale_configuration_and_rotated_gate_reference_are_rejected(self):
        result = self.api("post", self.first.actor, "registration-policies/", {**self.policy_data, "version": 2})
        self.assertStatus(result, 201)
        self.assertStatus(self.public("registration/submit/", self.data), 409)
        rotate_registration(self.first.actor, self.gate.pk)
        self.assertStatus(self.public("registration/form/", {"token": self.token}), 404)

    def test_denied_and_anonymous_configuration_changes(self):
        actor = self.member(self.first, "ordinary-member", Permission.VIEW)
        self.assertStatus(self.api("post", actor, "privacy-notices/", {
            "version": 2, "translations": {"en": "Synthetic"},
        }), 403)
        response = self.client.post(f"/api/v1/tenants/{self.first.tenant_id}/privacy-notices/", {}, format="json")
        self.assertStatus(response, 401)

    def test_rls_and_composite_keys_prevent_foreign_data(self):
        self.register()
        self.assertFalse(Visit.objects.exists())
        with scope(tenant_id=self.second.tenant_id):
            self.assertFalse(Visit.objects.exists())
            with self.assertRaises(DatabaseError):
                RegistrationPolicy.objects.create(tenant_id=self.second.tenant_id, branch=self.branch,
                    visitor_type=self.kind, notice_id=self.notice, version=1, created_by=self.second.admin.pk)

    def test_failed_audit_rolls_back_visit_and_consent(self):
        with patch("src.visitor_app.services.registration.audit", side_effect=RuntimeError("synthetic")):
            with self.assertRaises(RuntimeError):
                self.public("registration/submit/", self.data)
        with scope(tenant_id=self.first.tenant_id):
            self.assertFalse(Visit.objects.exists())
            self.assertFalse(ConsentEvidence.objects.exists())

    def test_induction_requires_video_quiz_and_acknowledgement(self):
        self.content()
        result = self.register()
        progress = self.begin(result["receipt"])
        self.assertNotIn("answer", progress["questions"][0])
        attempt = {"receipt": result["receipt"], "progress_id": progress["id"],
                   "answers": [0]*5, "acknowledged": True, "request_key": str(uuid4())}
        self.assertStatus(self.public("induction/attempt/", attempt), 400)
        self.assertStatus(self.public("induction/progress/", {
            "receipt": result["receipt"], "progress_id": progress["id"], "seconds": 180,
        }), 400)
        self.finish_video(result["receipt"], progress["id"])
        response = self.public("induction/attempt/", attempt)
        self.assertStatus(response, 200)
        self.assertTrue(response.json()["data"]["passed"])
        self.assertEqual(response.json()["data"]["score"], 100)
        self.assertEqual(self.public("induction/attempt/", attempt).json()["data"]["attempts"], 1)
        with scope(tenant_id=self.first.tenant_id):
            visit = Visit.objects.get(pk=result["id"])
            self.assertEqual(visit.state, "pending_approval")
            require_current_completion(visit)

    def test_attempt_limit_and_obsolete_content_block_completion(self):
        self.content()
        result = self.register()
        progress = self.begin(result["receipt"])
        self.finish_video(result["receipt"], progress["id"])
        attempt = {"receipt": result["receipt"], "progress_id": progress["id"],
                   "answers": [1]*5, "acknowledged": True, "request_key": str(uuid4())}
        for _ in range(3):
            attempt["request_key"] = str(uuid4())
            self.assertStatus(self.public("induction/attempt/", attempt), 200)
        attempt["request_key"] = str(uuid4())
        self.assertStatus(self.public("induction/attempt/", attempt), 400)
        self.content(version=2)
        self.assertStatus(self.public("induction/attempt/", attempt), 409)
        with scope(tenant_id=self.first.tenant_id), self.assertRaises(RegistrationConflict):
            require_current_completion(Visit.objects.get(pk=result["id"]))

    def test_receipt_scope_rejects_forgery_and_missing_csrf(self):
        self.assertStatus(self.public("induction/start/", {"receipt": "forged", "language": "en"}), 404)
        client = APIClient(enforce_csrf_checks=True)
        self.assertStatus(client.post("/api/v1/public/registration/form/", {"token": self.token}, format="json"), 403)

    def test_private_upload_validates_size_mime_and_authorization(self):
        result = self.api("post", self.first.actor, "registration-policies/", {
            **self.policy_data, "version": 2, "fields": {"photograph": "optional"},
            "upload_limits": {"photograph": 1024},
        })
        policy = result.json()["data"]["id"]
        with TemporaryDirectory() as root, override_settings(PRIVATE_UPLOAD_ROOT=root):
            data = {"token": self.token, "request_key": str(uuid4()), "policy_id": policy,
                    "category": "photograph", "consent": True, "language": "en"}
            data["file"] = SimpleUploadedFile("private.png", b"not-a-png", content_type="image/png")
            response = self.client.post("/api/v1/public/registration/upload/", data, format="multipart")
            self.assertStatus(response, 400)
            data["file"] = SimpleUploadedFile(
                "private.png", b"\x89PNG\r\n\x1a\nsyntheticIEND\xaeB`\x82", content_type="image/png",
            )
            response = self.client.post("/api/v1/public/registration/upload/", data, format="multipart")
            self.assertStatus(response, 201)
            upload_id = response.json()["data"]["id"]
            self.assertNotIn("storage_key", response.json()["data"])
            self.assertStatus(self.api("get", self.second.actor, f"registration-uploads/{upload_id}/"), 404)
            download = self.api("get", self.first.actor, f"registration-uploads/{upload_id}/")
            self.assertEqual(download.status_code, 200)
            self.assertEqual(download["Content-Type"], "image/png")
            self.assertIn("no-store", download["Cache-Control"].split(", "))
            self.assertNotIn("private.png", download["Content-Disposition"])
            self.assertTrue(b"".join(download.streaming_content).startswith(b"\x89PNG"))
            with scope(tenant_id=self.first.tenant_id):
                self.assertEqual(RegistrationUpload.objects.count(), 1)

    def test_assisted_registration_requires_current_gate_and_branch_assignment(self):
        guard = self.member(self.first, "registration-guard", Permission.GATE)
        data = {key: value for key, value in self.data.items() if key != "token"}
        data.update(gate_id=str(self.gate.pk), mode="assisted")
        self.assertStatus(self.api("post", guard, "visits/", data), 403)
        email = User.objects.get(pk=guard.user_id).email
        branch_access(self.first.actor, self.branch.pk, email=email, grant=True)
        change_guard(self.first.actor, self.gate.pk, email=email, grant=True)
        response = self.api("post", guard, "visits/", data)
        self.assertStatus(response, 200)
        with scope(tenant_id=self.first.tenant_id):
            visit = Visit.objects.get(pk=response.json()["data"]["id"])
            self.assertEqual(visit.assisting_actor, guard.user_id)
            self.assertEqual(ConsentEvidence.objects.get(visit=visit).assisting_actor, guard.user_id)
        data["request_key"] = str(uuid4())
        branch_access(self.first.actor, self.branch.pk, email=email, grant=False)
        self.assertStatus(self.api("post", guard, "visits/", data), 403)

    def test_host_pre_registration_is_limited_to_own_host_record(self):
        host = self.member(self.first, "registered-host")
        email = User.objects.get(pk=host.user_id).email
        # A host's employment data is separate from login membership.
        with scope(tenant_id=self.first.tenant_id):
            from src.organization_app.models import Department, Designation

            department = Department.objects.create(tenant_id=self.first.tenant_id, branch=self.branch,
                                                   name="Office", code="OFFICE")
            designation = Designation.objects.create(tenant_id=self.first.tenant_id, name="Host", code="HOST")
            employee = Employee.objects.create(tenant_id=self.first.tenant_id, branch=self.branch,
                department=department, designation=designation, name="Synthetic Host", code="HOST1", email=email,
                mobile="+10000000000", is_host=True, status="active")
        data = {key: value for key, value in self.data.items() if key != "token"}
        data.update(gate_id=str(self.gate.pk), mode="pre_registered", host_id=str(employee.pk))
        self.assertStatus(self.api("post", host, "visits/", data), 200)
        data["request_key"] = str(uuid4())
        data["host_id"] = str(uuid4())
        self.assertStatus(self.api("post", host, "visits/", data), 403)

    def test_disabled_latest_versions_do_not_fall_back_to_previous_versions(self):
        result = self.api("post", self.first.actor, "registration-policies/", {**self.policy_data, "version": 2})
        policy = result.json()["data"]["id"]
        self.assertStatus(self.api("patch", self.first.actor, f"registration-policies/{policy}/", {"enabled": False}), 200)
        response = self.public("registration/form/", {"token": self.token})
        self.assertEqual(response.json()["data"]["visitor_types"], [])
        self.assertStatus(self.public("registration/submit/", self.data), 409)
        self.assertStatus(self.api("patch", self.second.actor, f"registration-policies/{policy}/", {"enabled": True}), 404)

    def test_configuration_lists_are_bounded_and_denied_to_guards(self):
        self.assertEqual(self.api("get", self.first.actor, "privacy-notices/").json()["data"]["count"], 1)
        self.assertEqual(self.api("get", self.second.actor, "privacy-notices/").json()["data"]["count"], 0)
        guard = self.member(self.first, "config-guard", Permission.GATE)
        self.assertStatus(self.api("get", guard, "registration-policies/"), 403)
        self.assertStatus(self.api("get", self.first.actor, "privacy-notices/?page=0"), 400)

    def test_same_quiz_request_does_not_consume_another_attempt(self):
        self.content()
        result = self.register()
        progress = self.begin(result["receipt"])
        self.finish_video(result["receipt"], progress["id"])
        data = {"receipt": result["receipt"], "progress_id": progress["id"], "request_key": str(uuid4()),
                "answers": [1]*5, "acknowledged": True}
        first = self.public("induction/attempt/", data)
        second = self.public("induction/attempt/", data)
        self.assertEqual(first.json()["data"], second.json()["data"])
        self.assertEqual(second.json()["data"]["attempts"], 1)
        data["answers"] = [0]*5
        self.assertStatus(self.public("induction/attempt/", data), 409)

    def test_assisted_induction_records_authenticated_actor(self):
        from src.induction_app.models import InductionAttempt

        self.content()
        result = self.register()
        start = self.api("post", self.first.actor, "induction/start/", {"receipt": result["receipt"], "language": "en"})
        self.assertStatus(start, 200)
        progress = start.json()["data"]
        self.finish_video(result["receipt"], progress["id"])
        data = {"receipt": result["receipt"], "progress_id": progress["id"], "request_key": str(uuid4()),
                "answers": [0]*5, "acknowledged": True}
        self.assertStatus(self.api("post", self.second.actor, "induction/attempt/", data), 404)
        self.assertStatus(self.api("post", self.first.actor, "induction/attempt/", data), 200)
        with scope(tenant_id=self.first.tenant_id):
            self.assertEqual(InductionAttempt.objects.get().assisting_actor, self.first.admin.pk)

    def test_concurrent_duplicate_registrations_create_one_visit(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier

        from django.db import connections

        barrier = Barrier(2)

        def submit():
            try:
                barrier.wait(timeout=10)
                response = APIClient().post("/api/v1/public/registration/submit/", self.data, format="json")
                return response.status_code, response.json()["data"]
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            results = list(workers.map(lambda _: submit(), range(2)))
        self.assertEqual([status for status, _ in results], [200, 200])
        self.assertEqual(sum(result["created"] for _, result in results), 1)
        self.assertEqual(len({result["id"] for _, result in results}), 1)

    def test_pass_mark_requires_acknowledgement_and_new_content_invalidates_pass(self):
        self.content()
        result = self.register()
        progress = self.begin(result["receipt"])
        self.finish_video(result["receipt"], progress["id"])
        data = {"receipt": result["receipt"], "progress_id": progress["id"], "request_key": str(uuid4()),
                "answers": [0, 0, 0, 0, 1], "acknowledged": False}
        response = self.public("induction/attempt/", data)
        self.assertStatus(response, 200)
        self.assertEqual(response.json()["data"]["score"], 80)
        self.assertFalse(response.json()["data"]["passed"])
        data.update(request_key=str(uuid4()), acknowledged=True)
        self.assertTrue(self.public("induction/attempt/", data).json()["data"]["passed"])
        self.content(version=2)
        with scope(tenant_id=self.first.tenant_id), self.assertRaises(RegistrationConflict):
            require_current_completion(Visit.objects.get(pk=result["id"]))

    def test_induction_audit_failure_rolls_back_attempt_and_state(self):
        from src.induction_app.models import InductionAttempt

        self.content()
        result = self.register()
        progress = self.begin(result["receipt"])
        self.finish_video(result["receipt"], progress["id"])
        data = {"receipt": result["receipt"], "progress_id": progress["id"], "request_key": str(uuid4()),
                "answers": [0]*5, "acknowledged": True}
        with patch("src.induction_app.services.induction.audit", side_effect=RuntimeError("synthetic")):
            with self.assertRaises(RuntimeError):
                self.public("induction/attempt/", data)
        with scope(tenant_id=self.first.tenant_id):
            self.assertFalse(InductionAttempt.objects.exists())
            self.assertEqual(InductionProgress.objects.get(pk=progress["id"]).attempts, 0)
            self.assertEqual(Visit.objects.get(pk=result["id"]).state, "induction_required")

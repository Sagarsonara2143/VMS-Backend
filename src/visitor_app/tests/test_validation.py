"""Configuration validation requires no database or tenant data."""

from uuid import uuid4

from django.test import SimpleTestCase

from src.induction_app.serializers.content import AttemptInput, ContentInput
from ..serializers.registration import NoticeInput, PolicyInput, RegistrationInput


class ConfigurationValidationTests(SimpleTestCase):
    def test_notice_requires_nonempty_bounded_translations(self):
        for value in ({}, {"en": ""}, {"en": "x"*20001}, {"bad_language": "Synthetic"}, []):
            with self.subTest(value_type=type(value).__name__):
                self.assertFalse(NoticeInput(data={"version": 1, "translations": value}).is_valid())
        self.assertTrue(NoticeInput(data={"version": 1, "translations": {"en": "Synthetic", "hi": "Synthetic"}}).is_valid())

    def test_policy_rejects_unknown_fields_and_invalid_upload_limits(self):
        data = {"branch_id": uuid4(), "visitor_type_id": uuid4(), "notice_id": uuid4(), "version": 1}
        for extra in ({"tenant_id": uuid4()}, {"fields": {"aadhaar": "required"}},
                      {"upload_limits": {"photograph": 10485761}}, {"upload_limits": {"unknown": 1}}):
            with self.subTest(extra=extra):
                self.assertFalse(PolicyInput(data={**data, **extra}).is_valid())
        form = PolicyInput(data=data)
        self.assertTrue(form.is_valid())
        self.assertEqual(form.validated_data["upload_limits"]["photograph"], 2*1024*1024)
        self.assertEqual(form.validated_data["upload_limits"]["identity_document"], 5*1024*1024)

    def test_invalid_quiz_configuration_and_non_https_video_are_rejected(self):
        data = {"branch_id": uuid4(), "visitor_type_id": uuid4(), "version": 1}
        translation = {"video_url": "https://example.com/safety.mp4", "acknowledgement": "Synthetic",
                       "questions": [{"prompt": "Synthetic?", "options": ["Yes", "No"], "answer": 0}]}
        form = ContentInput(data={**data, "translations": {"en": translation}})
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.validated_data["pass_mark"], 80)
        self.assertEqual(form.validated_data["max_attempts"], 3)
        self.assertEqual(form.validated_data["duration_seconds"], 180)
        self.assertFalse(ContentInput(data={**data, "translations": {"en": {**translation, "video_url": "http://example.com"}}}).is_valid())
        self.assertFalse(ContentInput(data={**data, "translations": {"en": {**translation, "questions": []}}}).is_valid())

    def test_attempt_requires_retry_key_and_bounded_answers(self):
        data = {"receipt": "synthetic", "progress_id": uuid4(), "answers": [0]*5, "acknowledged": True}
        self.assertFalse(AttemptInput(data=data).is_valid())
        self.assertTrue(AttemptInput(data={**data, "request_key": uuid4()}).is_valid())
        self.assertFalse(AttemptInput(data={**data, "request_key": uuid4(), "answers": [-1]}).is_valid())

    def test_registration_rejects_hidden_fields_and_invalid_email(self):
        data = {"request_key": uuid4(), "policy_id": uuid4(), "purpose_id": uuid4(), "full_name": "Synthetic",
                "visit_date": "2027-01-01", "language": "en", "consent": True}
        self.assertFalse(RegistrationInput(data={**data, "state": "approved"}).is_valid())
        self.assertFalse(RegistrationInput(data={**data, "details": {"identity_number": "sensitive"}}).is_valid())
        self.assertFalse(RegistrationInput(data={**data, "details": {"email": "invalid"}}).is_valid())

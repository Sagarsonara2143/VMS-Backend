from rest_framework import serializers

from common.serializers import StrictInput
from src.visitor_app.serializers.registration import ReceiptInput


class ContentInput(StrictInput):
    branch_id = serializers.UUIDField()
    visitor_type_id = serializers.UUIDField()
    version = serializers.IntegerField(min_value=1)
    translations = serializers.JSONField()
    duration_seconds = serializers.IntegerField(min_value=1, max_value=3600, default=180)
    pass_mark = serializers.IntegerField(min_value=1, max_value=100, default=80)
    max_attempts = serializers.IntegerField(min_value=1, max_value=10, default=3)
    approved = serializers.BooleanField(default=False)
    enabled = serializers.BooleanField(default=True)

    def validate_translations(self, value):
        if not isinstance(value, dict) or not 1 <= len(value) <= 20:
            raise serializers.ValidationError("Provide translated safety content.")
        for language, content in value.items():
            if not isinstance(language, str) or not 2 <= len(language) <= 16:
                raise serializers.ValidationError("Use a language code.")
            if not isinstance(content, dict) or set(content) != {"video_url", "acknowledgement", "questions"}:
                raise serializers.ValidationError("Provide video, acknowledgement and quiz.")
            url = serializers.URLField(max_length=2048).run_validation(content["video_url"])
            if not url.startswith("https://"):
                raise serializers.ValidationError("Use a secure video URL.")
            serializers.CharField(max_length=5000).run_validation(content["acknowledgement"])
            questions = content["questions"]
            if not isinstance(questions, list) or not 1 <= len(questions) <= 20:
                raise serializers.ValidationError("Provide between one and twenty quiz questions.")
            for question in questions:
                if not isinstance(question, dict) or set(question) != {"prompt", "options", "answer"}:
                    raise serializers.ValidationError("Invalid quiz question.")
                serializers.CharField(max_length=1000).run_validation(question["prompt"])
                options = question["options"]
                if not isinstance(options, list) or not 2 <= len(options) <= 6:
                    raise serializers.ValidationError("Provide two to six answer options.")
                for option in options:
                    serializers.CharField(max_length=500).run_validation(option)
                answer = question["answer"]
                if type(answer) is not int or not 0 <= answer < len(options):
                    raise serializers.ValidationError("Choose a valid correct answer.")
        return value


class StartInput(ReceiptInput):
    language = serializers.CharField(max_length=16)


class ProgressInput(ReceiptInput):
    progress_id = serializers.UUIDField()
    seconds = serializers.IntegerField(min_value=0, max_value=3600)


class AttemptInput(ReceiptInput):
    request_key = serializers.UUIDField()
    progress_id = serializers.UUIDField()
    answers = serializers.ListField(child=serializers.IntegerField(min_value=0, max_value=5), max_length=20)
    acknowledged = serializers.BooleanField()

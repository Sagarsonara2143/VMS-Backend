"""Strict input shapes for account recovery and second-factor verification."""

from rest_framework import serializers

from common.serializers import StrictInput


class ForgotPasswordSerializer(StrictInput):
    email = serializers.EmailField(max_length=254, write_only=True)


class ResetPasswordSerializer(StrictInput):
    uid = serializers.UUIDField(write_only=True)
    token = serializers.CharField(max_length=128, write_only=True)
    new_password = serializers.CharField(max_length=1024, write_only=True, trim_whitespace=False)


class VerifyFactorSerializer(StrictInput):
    challenge = serializers.UUIDField(write_only=True)
    code = serializers.CharField(max_length=32, write_only=True)

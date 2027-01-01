"""Only deliberately public gate metadata leaves the registration resolver."""

from rest_framework import serializers

from common.serializers import StrictInput
from ..constants import MAX_REGISTRATION_TOKEN_LENGTH


class GuardChange(StrictInput):
    email = serializers.EmailField(max_length=254)
    grant = serializers.BooleanField()


class ResolveRegistration(StrictInput):
    token = serializers.CharField(max_length=MAX_REGISTRATION_TOKEN_LENGTH, trim_whitespace=False)


class EmptyInput(StrictInput):
    pass


class GuardSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    email = serializers.EmailField(source="user.email")


class AssignedGateSerializer(serializers.Serializer):
    id = serializers.UUIDField(source="gate_id")
    name = serializers.CharField(source="gate.name")
    code = serializers.CharField(source="gate.code")
    branch_name = serializers.CharField(source="branch.name")

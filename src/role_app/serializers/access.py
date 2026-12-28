"""Only named, tenant-wide actions are supported in this phase."""

from rest_framework import serializers

from common.serializers import StrictInput

from ..enums import Permission, SystemRole


class CreateRoleSerializer(StrictInput):
    name = serializers.CharField(max_length=100)
    permissions = serializers.MultipleChoiceField(choices=Permission.choices, allow_empty=False)

    def validate_name(self, value: str) -> str:
        if value.casefold() in {label.casefold() for label in SystemRole.labels}:
            raise serializers.ValidationError("Reserved system role.")
        return value


class AssignmentSerializer(StrictInput):
    email = serializers.EmailField(max_length=254, write_only=True)


class RoleSerializer(serializers.Serializer):
    id = serializers.UUIDField()
    name = serializers.CharField()
    system_key = serializers.CharField()
    permissions = serializers.SlugRelatedField(source="grants", many=True, read_only=True, slug_field="code")

"""Only public directory labels and opaque keys are exposed."""

from rest_framework import serializers


class TenantSerializer(serializers.Serializer):
    id = serializers.UUIDField(read_only=True)
    code = serializers.CharField(read_only=True)
    name = serializers.CharField(read_only=True)


class TenantPageSerializer(serializers.Serializer):
    page = serializers.IntegerField(min_value=1, max_value=1000000, default=1)

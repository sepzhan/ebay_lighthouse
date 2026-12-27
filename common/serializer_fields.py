from rest_framework import serializers


class LowercaseField(serializers.CharField):
    def to_internal_value(self, data: str) -> str:
        value = super().to_internal_value(data)
        return value.lower()

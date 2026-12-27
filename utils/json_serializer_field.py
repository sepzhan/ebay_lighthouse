# coding:utf-8
__author__ = "cwang14"

import json
import typing

from rest_framework import serializers


class JSONSerializerField(serializers.Field):  # type: ignore[type-arg]
    """Serializer for JSONField -- required to make field writable"""

    @typing.no_type_check
    def to_internal_value(self, data):
        return data

    @typing.no_type_check
    def to_representation(self, value):
        return json.loads(value)

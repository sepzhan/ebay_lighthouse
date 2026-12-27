from django.db.models.query_utils import DeferredAttribute
from django.utils import timezone
from drf_extension.serializer_error_handler import ValidatorMixin
from rest_framework import serializers

# CR
from rest_framework.exceptions import ValidationError

from common.const import VALID_TOGETHER_EXIST_ERROR
from net_tools.models import (
    ClearPassGroupNameToOwner,
    EndPointInfo,
    EndpointOwner,
    ExtraInterfaceMap,
    InterfaceBase,
)
from utils.structure import GeneralReturnData


class InterfaceSerializer(ValidatorMixin, serializers.ModelSerializer[InterfaceBase]):
    # pylint: disable=no-member
    # interface_name = serializers.CharField(source='name')
    # device_name = serializers.CharField(source='device.name', read_only=True,
    #                                     default=None)
    # description = serializers.CharField()
    type = serializers.SerializerMethodField()
    layer = serializers.SerializerMethodField()
    l2_type = serializers.SerializerMethodField()

    def get_type(self, obj: InterfaceBase) -> str:
        return obj.get_type_display()

    def get_layer(self, obj: InterfaceBase) -> str:
        return obj.get_layer_display()

    def get_l2_type(self, obj: InterfaceBase) -> str:
        return obj.get_l2_type_display()

    class Meta:
        model = InterfaceBase
        exclude = ["update_flag", "is_expired"]

    def is_cr_validated_when_status_is_maintain(self, attrs: GeneralReturnData) -> None:
        if not self.partial:
            return
        if not attrs["is_maintain"]:
            return
        cr_number = attrs.get("cr_number")
        cr_end_datetime = attrs.get("cr_end_datetime")
        if cr_number is None or cr_end_datetime is None:
            raise ValidationError(
                {
                    "error": VALID_TOGETHER_EXIST_ERROR,
                    "detail": {
                        "fields": ["cr_number", "cr_end_datetime"],
                        "message": [
                            "cr_end_datetime and cr_number must exist when device " "status change into maintain!"
                        ],
                    },
                }
            )
        if cr_end_datetime <= timezone.now():
            raise ValidationError({"cr_end_datetime": ["cr_end_datetime is invalid!"]})

    def validate(self, attrs: GeneralReturnData) -> GeneralReturnData:
        self.is_cr_validated_when_status_is_maintain(attrs)
        return attrs

    def update(self, instance: InterfaceBase, validated_data: GeneralReturnData) -> InterfaceBase:

        # when interface is_maintain change from True to False,
        # clean all cr info: cr_number, cr_end_datetime
        if instance.is_maintain and (not validated_data.get("is_maintain", True)):
            assert isinstance(InterfaceBase.cr_end_datetime, DeferredAttribute)
            assert isinstance(InterfaceBase.cr_number, DeferredAttribute)
            validated_data[InterfaceBase.cr_end_datetime.field_name] = None
            validated_data[InterfaceBase.cr_number.field_name] = ""
        return super().update(instance, validated_data)


class EndPointSerializer(ValidatorMixin, serializers.ModelSerializer[EndPointInfo]):
    description = serializers.SerializerMethodField()

    def get_description(self, obj: EndPointInfo) -> str:
        if InterfaceBase.objects.filter(device_name=obj.device_name, name=obj.interface_name).exists():
            interface = InterfaceBase.objects.filter(device_name=obj.device_name, name=obj.interface_name).first()
            assert interface is not None
            return interface.description
        return ""

    class Meta:
        model = EndPointInfo
        fields = [
            "id",
            "vlan",
            "mac_addr",
            "ip_addr",
            "last_sync_time",
            "interface_name",
            "device_name",
            "description",
            "is_expired",
        ]


class ExtraInterfaceMapSerializer(ValidatorMixin, serializers.ModelSerializer[ExtraInterfaceMap]):
    class Meta:
        model = ExtraInterfaceMap
        fields = "__all__"


class EndpointOwnerSerializer(ValidatorMixin, serializers.ModelSerializer[EndpointOwner]):
    class Meta:
        model = EndpointOwner
        fields = "__all__"


class ClearPassGroupNameToOwnerSerializer(ValidatorMixin, serializers.ModelSerializer[ClearPassGroupNameToOwner]):
    class Meta:
        model = ClearPassGroupNameToOwner
        fields = "__all__"

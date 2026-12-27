from __future__ import annotations

from django.db.models.query import QuerySet
from django.db.models.query_utils import DeferredAttribute
from django.utils import timezone
from drf_extension.serializer_error_handler import ValidatorMixin
from drf_extension.validators import UniqueTogetherValidator
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.validators import UniqueValidator

from common.const import IGNORED_DEVICE_STATUS, VALID_TOGETHER_EXIST_ERROR
from common.serializer_fields import LowercaseField
from lighthouse.celery import app
from net_tools.models import InterfaceBase
from utils.json_serializer_field import JSONSerializerField
from utils.structure import GeneralReturnData

from .models import (
    Device,
    DeviceOperationHistory,
    DeviceTag,
    Location,
    LocationTag,
    Model,
    Module,
)


class LocationTagSerializer(ValidatorMixin, serializers.ModelSerializer[LocationTag]):
    class Meta:
        model = LocationTag
        fields = "__all__"


class LocationSerializer(ValidatorMixin, serializers.ModelSerializer[Location]):
    network_code = LowercaseField(max_length=32, validators=[UniqueValidator(Location.objects.all())])
    tags = LocationTagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        source="tags", many=True, queryset=LocationTag.objects.all(), required=False
    )

    class Meta:
        model = Location
        fields = "__all__"


class LocationShortcutSerializer(ValidatorMixin, serializers.ModelSerializer[Location]):
    class Meta:
        model = Location
        fields = ["id", "network_code"]


class DeviceTagSerializer(ValidatorMixin, serializers.ModelSerializer[DeviceTag]):
    class Meta:
        model = DeviceTag
        fields = "__all__"


class DeviceSerializer(ValidatorMixin, serializers.ModelSerializer[Device]):
    # pylint: disable=no-member
    name = LowercaseField(max_length=64)
    location__network_code = serializers.CharField(source="location.network_code", read_only=True, default="")
    location__region = serializers.CharField(source="location.region", read_only=True, default="")
    device_model__pid = serializers.CharField(source="device_model.pid", read_only=True, default="")
    tags = DeviceTagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        source="tags", many=True, queryset=DeviceTag.objects.all(), required=False
    )

    class Meta:
        model = Device
        fields = "__all__"
        read_only_fields = ["interface_num", "module_num", "ap_count", "controller_ip"]

    def _is_undecom_device_specific_field_unique(
        self, attrs: GeneralReturnData, field_name: str, queryset: QuerySet[Device]
    ) -> None:
        """if
         -action is create, extract field from attrs, if attrs no definition, then
         use its default value
        else
         -get field value from its instance"""
        if "status" in attrs:
            status = attrs["status"]
        elif self.context and self.context["view"].action == "create":
            status = self.Meta.model._meta.get_field("status").default
        else:
            assert isinstance(self.instance, Device)
            status = self.instance.status
        if status in IGNORED_DEVICE_STATUS:
            return
        field_value = attrs.get(field_name) or (
            self.Meta.model._meta.get_field(field_name).default
            if (self.context and self.context["view"].action == "create")
            else getattr(self.instance, field_name)
        )
        unique_validator = UniqueTogetherValidator(queryset, fields=[field_name])
        unique_validator({field_name: field_value, "status": status}, self)

    def is_undecom_device_unique(self, attrs: GeneralReturnData) -> None:
        self._is_undecom_device_specific_field_unique(
            attrs=attrs, field_name="name", queryset=Device.objects.exclude(status__in=IGNORED_DEVICE_STATUS)
        )

    def is_undecom_serial_number_unique(self, attrs: GeneralReturnData) -> None:
        field_name = "serial_number"
        self._is_undecom_device_specific_field_unique(
            attrs=attrs,
            field_name=field_name,
            queryset=Device.objects.exclude(status__in=IGNORED_DEVICE_STATUS).exclude(serial_number=""),
        )

    def is_undecom_mgmt_ip_unique(self, attrs: GeneralReturnData) -> None:
        field_name = "mgmt_ip"
        self._is_undecom_device_specific_field_unique(
            attrs=attrs,
            field_name=field_name,
            queryset=Device.objects.exclude(status__in=IGNORED_DEVICE_STATUS).exclude(mgmt_ip=None),
        )

    def is_cr_validated_when_status_is_maintain(self, attrs: GeneralReturnData) -> None:
        if not self.partial:
            return
        if attrs.get("status") != Device.MAINTAIN:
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
                            "cr_end_datetime and cr_number must exist when device status change into maintain!"
                        ],
                    },
                }
            )
        if cr_end_datetime <= timezone.now():
            raise ValidationError({"cr_end_datetime": ["cr_end_datetime is invalid!"]})

    def validate_tag_ids(self, value: list[int]) -> list[int]:
        if len(value) <= 1:
            return value
        match self.context["request"]._request.method:  # pylint: disable=protected-access
            case "POST":
                dev_class = self.context["request"]._data.get("dev_class", None)  # pylint: disable=protected-access
            case "PATCH":
                assert isinstance(self.instance, Device)
                dev_class = self.instance.dev_class
            case _:
                dev_class = None
        if Device.Palo_Alto_Firewall == dev_class:
            raise serializers.ValidationError("For PaloAlto Firewall devices, only one tag is allowed at most")
        return value

    def validate(self, attrs: GeneralReturnData) -> GeneralReturnData:

        self.is_undecom_device_unique(attrs)

        self.is_undecom_serial_number_unique(attrs)

        self.is_undecom_mgmt_ip_unique(attrs)

        self.is_cr_validated_when_status_is_maintain(attrs)

        return attrs

    def _handle_airwave_status_sync(self, instance: Device, validated_data: GeneralReturnData) -> None:
        is_airwave_dev = instance.dev_class in [Device.Aruba_LWAP, Device.Aruba_WLC]
        is_status_change = "status" in validated_data
        if is_airwave_dev and is_status_change:

            is_prod_to_maintain = (instance.status == Device.PROD) and (validated_data.get("status") == Device.MAINTAIN)
            is_maintain_to_prod = (instance.status == Device.MAINTAIN) and (validated_data.get("status") == Device.PROD)

            task_name = "network.tasks.misc_tasks.sync_airwave_device_status"
            assert instance.location is not None
            kwargs = {
                "device_name": instance.name,
                "device_region": instance.location.region,
                "serial_number": instance.serial_number,
                "is_maintain": True,
            }
            if is_prod_to_maintain:
                app.send_task(task_name, kwargs=kwargs)
            elif is_maintain_to_prod:
                kwargs["is_maintain"] = False
                app.send_task(task_name, kwargs=kwargs)
            else:
                return

    def update(self, instance: Device, validated_data: GeneralReturnData) -> Device:

        # when device status change from maintain to others,
        # clean all cr info: cr_number, cr_start_datetime, cr_end_datetime
        self._maintain_to_prod(instance, validated_data)

        self._prod_to_other(instance, validated_data)

        self._handle_airwave_status_sync(instance, validated_data)
        return super().update(instance, validated_data)

    def _prod_to_other(self, instance: Device, validated_data: GeneralReturnData) -> None:
        liveness_check_classes = [Device.Aruba_LWAP]
        if instance.dev_class not in liveness_check_classes:
            return
        if instance.status == Device.PROD and (validated_data.get("status") != Device.PROD):
            if instance.liveness != Device.UNKNOWN:
                assert isinstance(Device.liveness, DeferredAttribute)
                assert isinstance(Device.liveness_check_start_datetime, DeferredAttribute)
                validated_data[Device.liveness.field_name] = Device.UNKNOWN
                validated_data[Device.liveness_check_start_datetime.field_name] = None

    def _maintain_to_prod(self, instance: Device, validated_data: GeneralReturnData) -> None:
        if instance.status == Device.MAINTAIN and (validated_data.get("status") == Device.PROD):
            if instance.dev_class in Device.SWITCH:
                app.send_task(
                    "network.tasks.misc_tasks.change_downlink_ap_status_to_maintain", kwargs={"dev_name": instance.name}
                )
            assert isinstance(Device.cr_start_datetime, DeferredAttribute)
            assert isinstance(Device.cr_end_datetime, DeferredAttribute)
            assert isinstance(Device.cr_number, DeferredAttribute)
            assert isinstance(Device.cr_type, DeferredAttribute)
            validated_data[Device.cr_start_datetime.field_name] = None
            validated_data[Device.cr_end_datetime.field_name] = None
            validated_data[Device.cr_number.field_name] = ""
            validated_data[Device.cr_type.field_name] = Device.NO_CR


class DeviceRetrieveSerializer(ValidatorMixin, serializers.ModelSerializer[Device]):
    name = LowercaseField(max_length=32)
    location__network_code = serializers.CharField(source="location.network_code", read_only=True, default="")
    location__region = serializers.CharField(source="location.region", read_only=True, default="")
    device_model__pid = serializers.CharField(source="device_model.pid", read_only=True, default="")
    interface_num = serializers.SerializerMethodField()
    module_num = serializers.SerializerMethodField()
    switch_connected_ap_num = serializers.SerializerMethodField()
    tags = DeviceTagSerializer(many=True, read_only=True)
    tag_ids = serializers.PrimaryKeyRelatedField(
        source="tags", many=True, queryset=DeviceTag.objects.all(), required=False
    )

    class Meta:
        model = Device
        fields = "__all__"
        # read_only_fields = ['interface_num', 'module_num', 'ap_count', 'controller_ip']

    def get_switch_connected_ap_num(self, obj: Device) -> int | None:
        if obj.dev_class in [*Device.SWITCH]:
            return Device.objects.filter(dev_class=Device.Aruba_LWAP, uplink_hostname=obj.name, status=Device.PROD).count()
        return None

    def get_interface_num(self, obj: Device) -> int | None:
        if obj.dev_class in [*Device.ROUTER, *Device.SWITCH]:
            return InterfaceBase.objects.filter(device_name=obj.name).count()
        return None

    def get_module_num(self, obj: Device) -> int | None:
        if obj.dev_class in [*Device.ROUTER, *Device.SWITCH]:
            return Module.objects.filter(device_id=obj.id, status=Module.PROD).count()
        return None


class ModelSerializer(ValidatorMixin, serializers.ModelSerializer[Model]):
    class Meta:
        model = Model
        fields = "__all__"


class ModuleSerializer(ValidatorMixin, serializers.ModelSerializer[Module]):
    model__pid = serializers.CharField(source="model.pid", read_only=True, default="")
    model__eol = serializers.DateField(source="model.eol", allow_null=True)
    model__eos = serializers.DateField(source="model.eos", allow_null=True)
    model__eovs = serializers.DateField(source="model.eovs", allow_null=True)
    model__eosw = serializers.DateField(source="model.eosw", allow_null=True)
    serial_number = serializers.CharField(read_only=True)
    device__name = serializers.CharField(source="device.name", read_only=True, default="")
    device__device_model__pid = serializers.CharField(source="device.device_model.pid", default="")

    class Meta:
        model = Module
        fields = "__all__"


class ModuleCreateUpdateSerializer(ValidatorMixin, serializers.ModelSerializer[Module]):
    class Meta:
        model = Module
        fields = "__all__"


class ModuleDetailSerializer(ValidatorMixin, serializers.ModelSerializer[Module]):
    model = ModelSerializer()
    device = DeviceSerializer()

    class Meta:
        model = Module
        fields = "__all__"


class LocationReportSerializer(ValidatorMixin, serializers.ModelSerializer[Location]):
    tags__name = serializers.SerializerMethodField(help_text="location tag name list")

    def get_tags__name(self, obj: Location) -> list[str]:
        assert obj.tags is not None
        return [t.name for t in obj.tags.all()]

    class Meta:
        model = Location
        exclude = ["tags"]


class DeviceReportSerializer(ValidatorMixin, serializers.ModelSerializer[Device]):
    location__network_code = serializers.CharField(source="location.network_code", default="")
    location__region = serializers.CharField(source="location.region", read_only=True, default="")
    device_model__pid = serializers.CharField(source="device_model.pid", default="")

    class Meta:
        model = Device
        fields = "__all__"


class ModelReportSerializer(ValidatorMixin, serializers.ModelSerializer[Model]):
    class Meta:
        model = Model
        fields = "__all__"


class ModuleReportSerializer(ValidatorMixin, serializers.ModelSerializer[Module]):
    device__name = serializers.CharField(source="device.name", default="")
    device__dev_class = serializers.CharField(source="device.dev_class", default="", help_text="device type")
    device__serial_number = serializers.CharField(source="device.serial_number", default="")
    device__device_model__pid = serializers.CharField(source="device.device_model.pid", default="")
    model__pid = serializers.CharField(source="model.pid", default="")
    model__eol = serializers.DateField(source="model.eol", allow_null=True)
    model__eos = serializers.DateField(source="model.eos", allow_null=True)
    model__eovs = serializers.DateField(source="model.eovs", allow_null=True)
    model__eosw = serializers.DateField(source="model.eosw", allow_null=True)

    class Meta:
        model = Module
        fields = "__all__"


class DeviceOperationHistorySerializer(serializers.ModelSerializer[DeviceOperationHistory]):
    operation_history = JSONSerializerField()

    class Meta:
        model = DeviceOperationHistory
        fields = "__all__"

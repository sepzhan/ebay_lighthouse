from django_filters import rest_framework as filters

from .models import (
    Device,
    DeviceOperationHistory,
    DeviceTag,
    Location,
    LocationTag,
    Model,
    Module,
)


class LocationTagFilter(filters.FilterSet):
    class Meta:
        model = LocationTag
        fields = {
            "name": ["contains", "icontains", "exact", "in"],
            "description": ["contains", "icontains"],
        }


class LocationFilter(filters.FilterSet):
    class Meta:
        model = Location
        fields = {
            "id": ["exact", "in"],
            "city": ["contains", "icontains", "exact", "in"],
            "network_code": ["contains", "icontains", "exact", "in"],
            "region": ["exact", "in"],
            "last_updated": ["gte", "lte"],
            "created_at": ["gte", "lte"],
            "address": ["contains", "icontains", "exact"],
            "tags__name": ["in"],
            "tags__id": ["in", "exact"],
        }


class DeviceTagFilter(filters.FilterSet):
    class Meta:
        model = DeviceTag
        fields = {
            "name": ["contains", "icontains", "exact", "in"],
            "description": ["contains", "icontains"],
        }


class DeviceFilter(filters.FilterSet):
    network_code__contains = filters.CharFilter(
        field_name="location__network_code", lookup_expr="icontains"
    )  # remove later
    network_code = filters.CharFilter(field_name="location__network_code", lookup_expr="exact")  # remove later

    class Meta:
        model = Device
        fields = {
            "id": ["exact", "in"],
            "name": ["contains", "icontains", "exact", "in"],
            "description": ["contains", "icontains"],
            "dev_class": ["exact", "in"],
            "serial_number": ["contains", "icontains", "exact", "in"],
            "status": ["exact", "in"],
            "firmware_version": ["contains", "icontains", "exact", "in"],
            "mgmt_ip": ["contains", "icontains", "exact", "in"],
            "cr_number": ["contains", "icontains", "exact", "in"],
            "last_updated": ["gte", "lte"],
            "created_at": ["gte", "lte"],
            "location__network_code": ["contains", "icontains", "exact", "in"],
            "location__region": ["contains", "icontains", "exact", "in"],
            "location__id": ["exact", "in"],
            "device_model__id": ["exact", "in"],
            "device_model__pid": ["contains", "icontains", "exact", "in"],
            "device_model__eol": ["gte", "lte", "contains", "icontains", "exact"],
            "device_model__eos": ["gte", "lte", "contains", "icontains", "exact"],
            "device_model__eovs": ["gte", "lte", "contains", "icontains", "exact"],
            "device_model__eosw": ["gte", "lte", "contains", "icontains", "exact"],
            "controller_ip": ["contains", "icontains", "exact", "in"],
            "uplink_hostname": ["contains", "icontains", "exact", "in"],
            "uplink_interface": ["contains", "icontains", "exact", "in"],
            "support_expire_date": ["gte", "lte"],
            "ethernet_mac": ["contains", "icontains", "exact", "in"],
            "wifi_mac": ["contains", "icontains", "exact", "in"],
            "controller_name": ["contains", "icontains", "exact", "in"],
            "mgmt_mac": ["contains", "icontains", "exact", "in"],
            "tags__name": ["in"],
            "tags__id": ["in", "exact"],
        }


class ModelFilter(filters.FilterSet):
    class Meta:
        model = Model
        fields = {
            "id": ["exact", "in"],
            "pid": ["contains", "icontains", "exact", "in"],
            "last_updated": ["gte", "lte"],
            "created_at": ["gte", "lte"],
            "eol": ["gte", "lte", "contains", "icontains", "exact"],
            "eos": ["gte", "lte", "contains", "icontains", "exact"],
            "eovs": ["gte", "lte", "contains", "icontains", "exact"],
            "eosw": ["gte", "lte", "contains", "icontains", "exact"],
            "type": ["exact", "in"],
        }


class ModuleFilter(filters.FilterSet):
    class Meta:
        model = Module
        fields = {
            "id": ["exact", "in"],
            "name": ["contains", "icontains"],
            "device__name": ["contains", "icontains", "exact", "in"],
            "model__pid": ["contains", "icontains", "exact", "in"],
            "status": ["exact", "in"],
            "last_updated": ["gte", "lte"],
            "created_at": ["gte", "lte"],
            "serial_number": ["contains", "icontains", "exact", "in"],
            "model__eol": ["gte", "lte", "contains", "icontains", "exact"],
            "model__eos": ["gte", "lte", "contains", "icontains", "exact"],
            "model__eovs": ["gte", "lte", "contains", "icontains", "exact"],
            "model__eosw": ["gte", "lte", "contains", "icontains", "exact"],
            "is_missing": ["exact"],
            "device__id": ["exact", "in"],
            "model__id": ["exact", "in"],
            "support_expire_date": ["gte", "lte"],
        }


class DeviceOperationHistoryFilter(filters.FilterSet):
    class Meta:
        model = DeviceOperationHistory
        fields = {
            "created_at": ["gte", "lte"],
            "dev_id": ["contains", "exact", "in"],
            "dev_name": ["contains", "icontains", "exact", "in"],
            "serial_number": ["contains", "icontains", "exact", "in"],
            "operation": ["contains", "icontains", "exact", "in"],
            "user": ["contains", "icontains", "exact", "in"],
        }

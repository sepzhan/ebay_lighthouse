from __future__ import annotations

from django.conf import settings
from django.db.models import QuerySet
from django_filters import rest_framework as filters
from rest_framework.exceptions import ParseError

from .models import (
    ClearPassGroupNameToOwner,
    EndPointInfo,
    EndpointOwner,
    ExtraInterfaceMap,
    InterfaceBase,
)


class EndPointFilter(filters.FilterSet):
    class Meta:
        model = EndPointInfo
        fields = {"mac_addr": ["exact", "in"], "ip_addr": ["exact", "in"], "is_expired": ["exact"]}


class InterfaceFilter(filters.FilterSet):
    class Meta:
        model = InterfaceBase
        fields = {
            "id": ["exact", "in"],
            "name": ["exact", "in", "contains", "icontains"],
            "location": ["exact", "in", "contains", "icontains"],
            "device_name": ["exact", "in", "contains", "icontains"],
            "description": ["exact", "in", "contains", "icontains"],
            "ip_addr": ["exact", "in", "contains", "icontains"],
            "ad_status": ["exact"],
            "op_status": ["exact"],
            "type": ["exact"],
            "layer": ["exact"],
            "l2_type": ["exact"],
            "is_maintain": ["exact"],
            "cr_number": ["contains", "icontains", "exact", "in"],
        }


class ExtraInterfaceMapFilter(filters.FilterSet):
    class Meta:
        model = ExtraInterfaceMap
        fields = {
            "id": ["exact"],
            "extra_format": ["contains", "icontains", "exact", "in"],
            "interface_format": ["contains", "icontains", "exact", "in"],
        }


class EndPointOwnerFilter(filters.FilterSet):
    def filter_queryset(self, queryset: QuerySet[EndpointOwner]) -> QuerySet[EndpointOwner]:
        mac_addrs = self.request.query_params.get("mac_addr__in", None)
        if mac_addrs and len(mac_addrs.split(",")) > settings.MAC_LEN_LIMIT:
            raise ParseError(detail="This operation is risky and can a small number of inquiries")
        device_names = self.request.query_params.get("device_name__in", None)
        if device_names and len(device_names.split(",")) > settings.DEVICE_NAMES_LEN_LIMIT:
            raise ParseError(detail="This operation is risky and can a small number of inquiries")
        return super().filter_queryset(queryset)

    class Meta:
        model = EndpointOwner
        fields = {
            "device_name": ["exact", "in"],
            "endpoint_name": ["exact", "in", "contains", "icontains"],
            "endpoint_owner": ["exact", "in", "contains", "icontains"],
            "endpoint_mac": ["exact", "in"],
            "endpoint_ip": ["exact", "in", "contains", "icontains"],
            "endpoint_type": ["exact", "in", "contains", "icontains"],
        }


class ClearPassGroupNameToOwnerFilter(filters.FilterSet):
    class Meta:
        model = ClearPassGroupNameToOwner
        fields = {
            "group_name": ["contains", "icontains", "exact", "in"],
            "app_support_owner": ["contains", "icontains", "exact", "in"],
            "app_sys": ["contains", "icontains", "exact", "in"],
            "support_DL": ["contains", "icontains", "exact", "in"],
        }

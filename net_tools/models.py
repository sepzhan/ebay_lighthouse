from __future__ import annotations

import logging
from collections import defaultdict
from typing import get_args

from django.db import models
from django.db.models import QuerySet
from django.utils import timezone
from drf_extension.serializer_error_handler import ValidatorMixin

# Create your models here.
from net_tools.utils.structures import Platform, PortStatus
from utils.structure import (
    DictStrAny,
    EndpointInfoClearPassDict,
    EndpointInfoDict,
    EndpointInfoNetBrainDict,
    EndpointSearchAccelerator,
)

logger = logging.getLogger(__name__)


class EndPointInfo(models.Model):
    NORMAL, PORTCHANNEL = 1, 2
    UPDATE_FLAG_CHOICES = [(1, "normal"), (2, "port channel")]

    mac_addr = models.CharField(max_length=17)
    ip_addr = models.GenericIPAddressField(null=True)
    vlan = models.CharField(max_length=8)

    device_name = models.CharField(max_length=32)
    interface_name = models.CharField(max_length=32)
    is_expired = models.BooleanField(default=False)
    last_sync_time = models.DateTimeField()
    update_flag = models.IntegerField(choices=UPDATE_FLAG_CHOICES, default=NORMAL)

    class Meta:
        indexes = [
            models.Index(fields=["device_name", "update_flag"]),
            models.Index(fields=["device_name", "interface_name", "mac_addr", "vlan"]),
            models.Index(fields=["mac_addr", "is_expired", "device_name", "interface_name", "vlan", "last_sync_time"]),
        ]


class InterfaceBase(ValidatorMixin, models.Model):
    L2, L3 = "L2", "L3"
    LAYER_CHOICES = [(L2, L2), (L3, L3)]
    PORT_GROUP = NORMAL, PORTCHANNEL, MIX = get_args(PortStatus)
    UPDATE_FLAG_CHOICES = [(port_status, port_status) for port_status in PORT_GROUP]
    PHYSICAL, LOGICAL = "physical", "logical"
    TYPE_CHOICES = [(PHYSICAL, "physical"), (LOGICAL, "logical")]
    ACCESS, TRUNK = "access", "trunk"
    L2_TYPE_CHOICES = [(ACCESS, "access"), (TRUNK, "trunk")]
    device_name = models.CharField(max_length=64)
    name = models.CharField(max_length=64)
    description = models.CharField(max_length=128, blank=True)
    ad_status = models.BooleanField(default=True)
    op_status = models.BooleanField(default=True)
    layer = models.CharField(max_length=8, choices=LAYER_CHOICES)
    mac_addr = models.CharField(max_length=17)
    ip_addr = models.GenericIPAddressField(null=True)
    is_expired = models.BooleanField(default=False)
    update_flag = models.IntegerField(choices=UPDATE_FLAG_CHOICES, default=NORMAL)
    last_updated = models.DateTimeField(auto_now=True)

    location = models.CharField(max_length=64, default=None, null=True)
    module = models.CharField(max_length=64, blank=True, default=None, null=True)
    type = models.CharField(choices=TYPE_CHOICES, max_length=32, default=None, null=True)
    l2_type = models.CharField(choices=L2_TYPE_CHOICES, max_length=32, default=None, null=True)
    speed = models.CharField(max_length=64, default=None, null=True)
    duplex = models.CharField(max_length=64, default=None, null=True)
    vlan_list = models.TextField(blank=True, default="", null=True)
    is_maintain = models.BooleanField(default=False)
    cr_number = models.CharField(max_length=64, default="", blank=True)
    cr_end_datetime = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [
            models.Index(fields=["device_name", "update_flag"]),
            models.Index(fields=["device_name", "name", "description"]),
            models.Index(fields=["device_name", "is_expired"]),
        ]


class ExtraInterfaceMap(models.Model):
    extra_format = models.CharField(max_length=64, default=None, null=True)
    interface_format = models.CharField(max_length=64, default=None, null=True)


# class L2InterfaceDetail(InterfaceBase):
#     ACCESS, TRUNk = 'access', 'trunk'
#     TYPE_CHOICES = [
#         (ACCESS, 'access'),
#         (TRUNk, 'trunk')
#     ]
#     type = models.CharField(max_length=8, choices=TYPE_CHOICES)
#     vlan_list = JSONField(default=list, blank=True)
#
#
# class L3InterfaceDetail(InterfaceBase):
#     ip_addr = models.GenericIPAddressField()


class EndpointOwner(models.Model):
    device_name = models.CharField(max_length=64)
    switch_port = models.CharField(max_length=32)
    port_description = models.CharField(max_length=128, blank=True)
    port_status = models.BooleanField(default=True)
    is_expired = models.BooleanField(default=False)
    last_sync_time = models.DateTimeField()
    endpoint_name = models.CharField(max_length=64)
    endpoint_owner = models.CharField(max_length=255)
    endpoint_type = models.CharField(max_length=64)
    endpoint_mac = models.CharField(max_length=17)
    endpoint_ip = models.GenericIPAddressField(blank=True, null=True)
    PLATFORM_GROUP = CLEARPASS, SMARTIT, LEGACYTABLE, UNKNOWN, IPAM = get_args(Platform)
    platform_choices = [(platform, platform) for platform in PLATFORM_GROUP]
    platform = models.CharField(max_length=11, choices=platform_choices)

    class Meta:
        indexes = [
            models.Index(fields=["device_name"]),
            models.Index(fields=["is_expired", "device_name", "last_sync_time"]),
            models.Index(fields=["device_name", "endpoint_mac"]),
        ]

    @classmethod
    def _generate_accelerator(cls, old_endpoints: QuerySet[EndpointOwner]) -> EndpointSearchAccelerator:
        accelerator: EndpointSearchAccelerator = defaultdict(
            lambda: defaultdict(
                lambda: defaultdict(
                    lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(bool))))
                )
            )
        )
        # {"device_name":{"switch_port":{"endpoint_name":{"endpoint_type":{"endpoint_owner":{"endpoint_mac": {"endpoint_ip":1}}}}}}}
        for oep in old_endpoints:
            accelerator[oep.device_name][oep.switch_port][oep.endpoint_name][oep.endpoint_type][oep.endpoint_owner][
                oep.endpoint_mac
            ][oep.endpoint_ip] = oep.id
        return accelerator

    @classmethod
    def _get_endpoint_from_accelerator(
        cls, accelerator: EndpointSearchAccelerator, device_name: str, endpoint: EndpointInfoDict
    ) -> int | bool:
        return accelerator[device_name][endpoint["switch_port"]][endpoint["endpoint_name"]][endpoint["endpoint_type"]][
            endpoint["endpoint_owner"]
        ][endpoint["endpoint_mac"]][endpoint["endpoint_ip"]]

    @classmethod
    def do_update_for_clearpass(cls, all_device_endpoint_info: list[EndpointInfoClearPassDict]) -> None:
        old_endpoints = cls.objects.filter(platform=EndpointOwner.CLEARPASS)
        # set all this device endpoint data is expired
        old_endpoints.update(is_expired=True)

        new_endpoints = []
        update_endpoint_id_list = []
        accelerator = cls._generate_accelerator(old_endpoints)
        for update_endpoint_info in all_device_endpoint_info:
            device_name = update_endpoint_info["device_name"]

            for endpoint in update_endpoint_info["endpoint_list"]:
                # if endpoint data exist, set update status as latest
                # else create endpoint data and set update status as latest
                if ed_id := cls._get_endpoint_from_accelerator(accelerator, device_name, endpoint):
                    update_endpoint_id_list.append(ed_id)
                else:
                    new_endpoints.append(
                        cls(
                            device_name=device_name,
                            switch_port=endpoint["switch_port"],
                            endpoint_name=endpoint["endpoint_name"],
                            endpoint_type=endpoint["endpoint_type"],
                            endpoint_owner=endpoint["endpoint_owner"],
                            endpoint_mac=endpoint["endpoint_mac"],
                            endpoint_ip=endpoint["endpoint_ip"],
                            platform=EndpointOwner.CLEARPASS,
                            is_expired=False,
                            last_sync_time=timezone.now(),
                        )
                    )
        cls.objects.filter(id__in=update_endpoint_id_list).update(is_expired=False, last_sync_time=timezone.now())
        if new_endpoints:
            cls.objects.bulk_create(new_endpoints, batch_size=100)
        # delete all expired
        cls.objects.filter(platform=EndpointOwner.CLEARPASS, is_expired=True).delete()

    @classmethod
    def do_update_for_netbrain(cls, endpoint_info: EndpointInfoNetBrainDict) -> None:
        endpoint_mac = endpoint_info["endpoint_mac"]
        end_points = EndpointOwner.objects.filter(endpoint_mac=endpoint_mac)
        end_points.update(is_expired=True)
        accelerator: dict[
            str, dict[str, dict[str, dict[bool, dict[str, dict[str | None, dict[str, dict[str, dict[str, int]]]]]]]]
        ] = defaultdict(
            lambda: defaultdict(
                lambda: defaultdict(
                    lambda: defaultdict(
                        lambda: defaultdict(
                            lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(lambda: defaultdict(bool))))
                        )
                    )
                )
            )
        )
        for ep in end_points:
            accelerator[ep.device_name][ep.switch_port][ep.port_description][ep.port_status][ep.endpoint_name][
                ep.endpoint_ip
            ][ep.endpoint_owner][ep.endpoint_type][ep.platform] = ep.id
        new_endpoints = []
        update_endpoint_id_list = []
        for _endpoint in endpoint_info["endpoint_list"]:
            # if endpoint data exist, set update status as latest
            # else create endpoint data and set update status as latest
            if ed_id := accelerator[_endpoint["device_name"]][_endpoint["switch_port"]][_endpoint["port_description"]][
                _endpoint["port_status"]
            ][_endpoint["endpoint_name"]][_endpoint["endpoint_ip"]][_endpoint["endpoint_owner"]][
                _endpoint["endpoint_type"]
            ][
                _endpoint["platform"]
            ]:
                update_endpoint_id_list.append(ed_id)
            else:
                new_endpoints.append(
                    EndpointOwner(
                        device_name=_endpoint["device_name"],
                        switch_port=_endpoint["switch_port"],
                        port_description=_endpoint["port_description"],
                        port_status=_endpoint["port_status"],
                        endpoint_name=_endpoint["endpoint_name"],
                        endpoint_type=_endpoint["endpoint_type"],
                        endpoint_owner=_endpoint["endpoint_owner"],
                        endpoint_mac=_endpoint["endpoint_mac"],
                        endpoint_ip=_endpoint["endpoint_ip"],
                        platform=_endpoint["platform"],
                        is_expired=False,
                        last_sync_time=timezone.now(),
                    )
                )
        EndpointOwner.objects.filter(id__in=update_endpoint_id_list).update(
            is_expired=False, last_sync_time=timezone.now()
        )
        EndpointOwner.objects.bulk_create(new_endpoints)
        EndpointOwner.objects.filter(endpoint_mac=endpoint_mac, is_expired=True).delete()
        logger.info(f"The mac: {endpoint_mac} update successful")


class ClearPassGroupNameToOwner(models.Model):
    group_name = models.CharField(max_length=64)
    app_support_owner = models.CharField(max_length=64)
    app_sys = models.CharField(max_length=64)
    support_DL = models.CharField(max_length=255)

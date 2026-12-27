from __future__ import annotations

import json
import typing
from collections import defaultdict
from copy import copy
from datetime import date, datetime
from decimal import Decimal
from typing import Any, get_args

import django_stubs_ext
from django.db import models, transaction
from django.db.models import Case, ManyToOneRel
from django.db.models.expressions import CombinedExpression
from django.db.models.fields import Field
from django.db.models.query_utils import DeferredAttribute
from django.forms import model_to_dict
from django.utils import timezone
from django_mysql.models import JSONField

from common.middleware import get_current_user
from utils.structure import DeviceDataDict

from .utils.exception import NotAllowFInUpdateDevice
from .utils.structures import (
    AudioCodesClass,
    CycladesClass,
    DeviceClass,
    DeviceStatus,
    DeviceTagDict,
    FirewallClass,
    LoadBalancerClass,
    LocationTagDict,
    RouterClass,
    SwitchClass,
    UnclassifiedDeviceClass,
    WifiClass,
    ZabbixServerClass,
)

django_stubs_ext.monkeypatch()


class CRUD(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    last_updated = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-id"]
        abstract = True

    def to_dict(self) -> dict[str, Any]:
        res = model_to_dict(self)
        for field in self._meta.get_fields():
            if isinstance(field, ManyToOneRel):
                continue
            assert isinstance(field, Field)
            field_value = getattr(self, field.attname, None)
            if isinstance(field_value, datetime):
                res[field.name] = field_value.isoformat()
            if isinstance(field_value, date):
                res[field.name] = field_value.strftime("%Y-%m-%d")
            if isinstance(field_value, Decimal):
                res[field.name] = str(field_value)
            else:
                res[field.name] = str(field_value)
        return res

    def save(self, *args: Any, **kwargs: Any) -> None:
        if kwargs.get("update_fields"):
            kwargs["update_fields"] = list(set(list(kwargs["update_fields"]) + ["last_updated"]))
        return super().save(*args, **kwargs)


class LocationTag(models.Model):
    name = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=256)

    def to_dict(self) -> LocationTagDict:
        return {"name": self.name, "description": self.description}


class Location(CRUD):
    EMEA, AMER, APAC = "emea", "amer", "apac"
    REGION_CHOICES = [(EMEA, "EMEA"), (AMER, "AMER"), (APAC, "APAC")]
    region = models.CharField(max_length=32, choices=REGION_CHOICES)
    city = models.CharField(max_length=64)
    network_code = models.CharField(max_length=32, unique=True)
    wpr_code = models.CharField(verbose_name="work place resource", max_length=32, default="", blank=True)
    site_location_code = models.CharField(max_length=32, default="", blank=True)
    dc_env = models.CharField(verbose_name="data center environment", max_length=64, default="", blank=True)
    address = models.CharField(max_length=128, default="", blank=True)
    work_hours = models.CharField(max_length=32, default="", blank=True)
    contact_name = models.CharField(max_length=32, default="", blank=True)
    contact_email = models.CharField(max_length=32, default="", blank=True)
    contact_group = models.CharField(max_length=32, default="", blank=True)
    longitude = models.DecimalField(max_digits=7, decimal_places=4)
    latitude = models.DecimalField(max_digits=7, decimal_places=4)
    annotation = models.TextField(default="", blank=True)
    tags = models.ManyToManyField(LocationTag, related_name="locations", db_constraint=False, null=True)


class Model(CRUD):
    DEVICE, MODULE = "device", "module"
    type_choices = [
        (DEVICE, DEVICE),
        (MODULE, MODULE),
    ]

    pid = models.CharField(max_length=32)
    eol = models.DateField(null=True)
    eos = models.DateField(null=True)
    eovs = models.DateField(null=True)
    eosw = models.DateField(null=True)
    type = models.CharField(max_length=32, choices=type_choices, default=MODULE)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["pid", "type"], name="pid_type_unique"),
        ]


class DeviceTag(models.Model):
    name = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=256)

    def to_dict(self) -> DeviceTagDict:
        return {"name": self.name, "description": self.description}


class DeviceQuerySet(models.QuerySet["Device"]):  # pylint: disable=unsubscriptable-object
    class DeviceOperationRecorder:
        def __init__(self, operator: str) -> None:
            self.operator = operator
            self.records: list[DeviceOperationHistory] = []

        def add_update_record(self, old_instance: Device, update_fields: dict[str, Any]) -> None:
            old_instance_dict = old_instance.to_dict()
            new_instance_dict = copy(old_instance_dict)
            for k, v in update_fields.items():
                if isinstance(v, datetime):
                    v = v.isoformat()
                new_instance_dict[k] = v
            log_msg = f"update fields: {update_fields}"
            operation_history = {
                "old": old_instance_dict,
                "new": new_instance_dict,
                "change": list(update_fields.keys()),
                "detail": log_msg,
            }
            record = DeviceOperationHistory(
                dev_id=old_instance_dict["id"],
                dev_name=new_instance_dict["name"],
                serial_number=new_instance_dict["serial_number"],
                operation=DeviceOperationHistory.UPDATE,
                operation_history=json.dumps(operation_history),
                user=self.operator,
            )
            self.records.append(record)

        def save_record(self) -> None:
            DeviceOperationHistory.objects.bulk_create(self.records, batch_size=100)

    @typing.no_type_check
    def update(self, **kwargs: Any) -> int:
        self._fetch_all()
        _result_cache = copy(self._result_cache)
        with transaction.atomic():
            rows = super().update(**kwargs)
            self._record_update(_result_cache, kwargs)
        return rows

    def _record_update(self, result_cache: list[Device], updated_fields: dict[str, Any]) -> None:
        parsed_updated_fields = {}
        pk_2_update_fields: dict[str, dict[str, Any]] = defaultdict(dict)
        for field_name, val in updated_fields.items():
            if isinstance(val, CombinedExpression):
                raise NotAllowFInUpdateDevice(str(val))
            if isinstance(val, Case):
                when_list = val.cases
                for when in when_list:
                    _, condition, then, lookups = when.identity
                    pk = lookups[1][0][1]
                    pk_2_update_fields[(str(pk))][field_name] = when.result.value
                continue
            parsed_updated_fields[field_name] = val
        recorder = self.DeviceOperationRecorder(operator=get_current_user())
        assert result_cache is not None
        for dev in result_cache:
            if _update_fields := pk_2_update_fields.get(str(dev.id)):
                recorder.add_update_record(dev, _update_fields)
                continue
            recorder.add_update_record(dev, parsed_updated_fields)
        recorder.save_record()


class Device(CRUD):
    V2C, V3 = "v2c", "v3"
    DEV_VERSION_CHOICES = [(V2C, "v2c"), (V3, "v3")]
    ROUTER = (Cisco_Router, Juniper_Router, SP_Managed_Router, Cisco_IOS_XR) = get_args(RouterClass)
    SWITCH = (Cisco_IOS_Switch, Cisco_Catalyst_Switch, Arista_Switch, Cisco_Nexus_Switch) = get_args(SwitchClass)
    FIREWALL = (Palo_Alto_Firewall,) = get_args(FirewallClass)
    LOAD_BALANCER = F5_Load_Balancer = get_args(LoadBalancerClass)
    CYCLADES = (Cyclades, End_System) = get_args(CycladesClass)
    WIFI = (Aruba_LWAP, Aruba_WLC, Airwave_Server, Cape_Sensor) = get_args(WifiClass)

    UNCLASSIFIED_DEVICE = get_args(UnclassifiedDeviceClass)[0]
    ZABBIX_SERVER = get_args(ZabbixServerClass)[0]
    AUDIOCODES = get_args(AudioCodesClass)[0]

    DEV_CLASSES = get_args(DeviceClass)
    DEV_CLASS_CHOICES = [(dev_class, dev_class) for dev_class in DEV_CLASSES]

    PRE_PROD, PROD, MAINTAIN, DECOM, DISPOSE = get_args(DeviceStatus)
    IGNORED_DEVICE_STATUS = [DECOM, DISPOSE]
    STATUS_CHOICES = [
        (PRE_PROD, "Pre Prod"),
        (PROD, "Prod"),
        (MAINTAIN, "Maintain"),
        (DECOM, "Decom"),
        (DISPOSE, "Dispose"),
    ]

    # cr
    NO_CR, PRIMARY, SECONDARY = "No Cr", "Primary", "Secondary"
    CR_TYPE_CHOICES = [(PRIMARY, PRIMARY), (SECONDARY, SECONDARY), (NO_CR, NO_CR)]

    # liveness
    (ALIVE, LOST, WAITING_CHECK, CHECKING, UNKNOWN) = ("Alive", "Lost", "Waiting Check", "Checking", "Unknown")
    LIVENESS_CHOICES = [
        (ALIVE, ALIVE),
        (LOST, LOST),
        (WAITING_CHECK, WAITING_CHECK),
        (CHECKING, CHECKING),
        (UNKNOWN, UNKNOWN),
    ]

    # user input fields
    location = models.ForeignKey(Location, on_delete=models.DO_NOTHING, db_constraint=False, null=True)
    dev_class: models.CharField[DeviceClass, DeviceClass] = models.CharField(
        max_length=32, choices=DEV_CLASS_CHOICES
    )  # type: ignore
    name = models.CharField(max_length=64)
    snmp_version = models.CharField(choices=DEV_VERSION_CHOICES, max_length=8, default=V2C, blank=True)
    mgmt_ip = models.GenericIPAddressField(null=True, blank=True)
    status: models.CharField[DeviceStatus, DeviceStatus] = models.CharField(
        max_length=16, choices=STATUS_CHOICES, default=PROD
    )  # type: ignore

    # auto retrieve fields
    description = models.CharField(max_length=512, default="", blank=True)
    device_model = models.ForeignKey(Model, on_delete=models.PROTECT, db_constraint=False, null=True)
    serial_number = models.CharField(max_length=32, default="", blank=True)
    vendor = models.CharField(max_length=32, default="", blank=True)
    firmware_version = models.CharField(max_length=64, default="", blank=True)
    mgmt_mac = models.CharField(max_length=32, default="", blank=True)
    licenses = JSONField(default=list, blank=True)
    tags = models.ManyToManyField(DeviceTag, related_name="devices", db_constraint=False, null=True)

    # cr
    cr_number = models.CharField(max_length=64, default="", blank=True)
    cr_start_datetime = models.DateTimeField(null=True, blank=True)
    cr_end_datetime = models.DateTimeField(null=True, blank=True)
    cr_type = models.CharField(max_length=16, choices=CR_TYPE_CHOICES, default=NO_CR)

    # liveness
    liveness = models.CharField(max_length=16, choices=LIVENESS_CHOICES, default=UNKNOWN)
    liveness_check_start_datetime = models.DateTimeField(null=True, default=None)

    # for controller
    wlc_connected_ap_num = models.IntegerField(null=True, default=None)

    # for ap
    controller_ip = models.GenericIPAddressField(null=True, default=None)
    uplink_hostname = models.CharField(max_length=32, null=True, default=None)
    uplink_interface = models.CharField(max_length=32, null=True, default=None)
    controller_name = models.CharField(max_length=32, null=True, default=None)

    purchase_date = models.DateField(null=True, blank=True)
    support_start_date = models.DateField(null=True, blank=True)
    support_expire_date = models.DateField(null=True, blank=True)

    # for cape sensor
    ethernet_mac = models.CharField(max_length=32, default="", blank=True)
    wifi_mac = models.CharField(max_length=32, default="", blank=True)

    objects = DeviceQuerySet.as_manager()

    @property
    def device_info(self) -> DeviceDataDict:
        assert isinstance(self.device_model, Model)
        return {"id": self.id, "name": self.name, "dev_class": self.dev_class, "model": self.device_model.pid}

    def is_device_under_cr_duration(self) -> bool:
        if self.cr_start_datetime and self.cr_end_datetime:
            if self.cr_start_datetime <= timezone.now() <= self.cr_end_datetime:
                return True
        return False


class Module(CRUD):
    PRE_PROD, PROD, MAINTAIN, DECOM, DISPOSE = ("pre_prod", "prod", "maintain", "decom", "dispose")
    STATUS_CHOICES = [
        (PRE_PROD, "Pre Prod"),
        (PROD, "Prod"),
        (MAINTAIN, "Maintain"),
        (DECOM, "Decom"),
        (DISPOSE, "Dispose"),
    ]

    device = models.ForeignKey(Device, on_delete=models.CASCADE, null=True, db_constraint=False)
    model = models.ForeignKey(Model, on_delete=models.PROTECT, null=True, db_constraint=True)
    name = models.CharField(max_length=128)
    serial_number = models.CharField(max_length=32, unique=True)
    status = models.CharField(max_length=16, choices=STATUS_CHOICES, default=PROD)
    is_missing = models.BooleanField(default=False)
    replacement = models.CharField(max_length=32, null=True, blank=True, default="")

    purchase_date = models.DateField(null=True, blank=True)
    support_start_date = models.DateField(null=True, blank=True)
    support_expire_date = models.DateField(null=True, blank=True)

    def refresh_info(self, module_info: dict[str, str]) -> bool:
        update_fields = ["last_updated"]
        if self.is_missing:
            self.is_missing = False
            update_fields.append("is_missing")
        if self.device_id != module_info["device_id"] or self.name != module_info["name"]:  # pylint: disable= E0203
            self.device_id = module_info["device_id"]  # pylint: disable= W0201
            self.name = module_info["name"]
            update_fields.extend(["device_id", "name"])
        if self.model_id != module_info["model_id"]:
            self.model_id = module_info["model_id"]
            update_fields.extend(["model_id"])
        if len(update_fields) > 1:
            self.save(update_fields=update_fields)
            return True
        return False

    def change_status(self, new_status: DeviceStatus) -> None:
        self.status = new_status
        assert isinstance(Module.status, DeferredAttribute)
        self.save(update_fields=[Module.status.field_name])  # pylint: disable=no-member


class DeviceOperationHistory(CRUD):
    DELETE, ADD, UPDATE, M2M_CHANGE = ("Delete", "Add", "Update", "M2M Change")
    OPERATION_CHOICES = [
        (DELETE, "Delete"),
        (ADD, "Add"),
        (UPDATE, "Update"),
        (M2M_CHANGE, "M2M Change"),
    ]

    dev_id = models.IntegerField(default=None, null=True)
    dev_name = models.CharField(max_length=32)
    serial_number = models.CharField(max_length=32, default="", blank=True)
    operation = models.CharField(max_length=16, choices=OPERATION_CHOICES)
    operation_history = models.TextField()
    user = models.CharField(max_length=32, null=True)

    class Meta:
        indexes = [
            models.Index(fields=["dev_id"]),
            models.Index(fields=["dev_name"]),
            models.Index(fields=["serial_number"]),
            models.Index(fields=["operation"]),
        ]


class WlcPeer(CRUD):
    wlc_name = models.CharField(max_length=32)
    peer_name = models.CharField(max_length=32)

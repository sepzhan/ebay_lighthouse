from __future__ import annotations

import logging
from typing import Optional

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils import timezone

from network.models import Device, Model
from network.serializers import DeviceSerializer
from network.utils.structures import DeviceDict, DeviceStatus
from utils.aruba_api import ApOrController, DeviceNameSN

logger = logging.getLogger(__name__)


def _get_reached_not_dispose_device_sn_2_status_map(reached_device: QuerySet[Device]) -> dict[str, DeviceStatus]:
    not_dispose = ~Q(status=Device.DISPOSE)
    ap_type = Q(dev_class__in=[Device.Aruba_LWAP, Device.Aruba_WLC])
    ap_not_dispose_condition = Q(not_dispose, ap_type)
    reached_device_qs = reached_device.filter(ap_not_dispose_condition).only("serial_number", "status")
    sn_status_map = dict((dev.serial_number, dev.status) for dev in reached_device_qs)
    return sn_status_map


def _get_reached_prod_device_name_and_sn_list(
    reached_device: QuerySet[Device],
) -> list[tuple[str, Optional[str], Optional[str]]]:
    prod = Q(status=Device.PROD)
    ap_type = Q(dev_class__in=[Device.Aruba_LWAP, Device.Aruba_WLC])
    ap_prod_condition = Q(prod, ap_type)
    name_sn_prod_list = list(reached_device.filter(ap_prod_condition).values_list("name", "serial_number", "mgmt_ip"))
    return name_sn_prod_list


def _get_sn_if_conflict_name_exist(ap: ApOrController, name_2_sn_map: dict[str, str]) -> Optional[str]:
    serial_number = name_2_sn_map.get(ap.name)
    if serial_number and serial_number != ap.serial_number:
        return serial_number
    return None


def _get_sn_if_conflict_mgmt_ip_exist(ap: ApOrController, mgmt_ip_2_sn_map: dict[Optional[str], str]) -> Optional[str]:
    serial_number = mgmt_ip_2_sn_map.get(ap.mgmt_ip)
    if serial_number and serial_number != ap.serial_number:
        return serial_number
    return None


def category_dev(
    ap_list: list[ApOrController], reached_device: QuerySet[Device]
) -> tuple[list[ApOrController], list[ApOrController], list[DeviceNameSN], list[DeviceNameSN], list[ApOrController]]:
    add_dev: list[ApOrController] = []
    update_dev: list[ApOrController] = []
    miss_dev: list[DeviceNameSN] = []
    decomed_dev: list[DeviceNameSN] = []
    ignore_dev = []

    sn_2_status_map = _get_reached_not_dispose_device_sn_2_status_map(reached_device)
    prod_reached_device_info_list = _get_reached_prod_device_name_and_sn_list(reached_device)

    name_2_sn_map = {}
    mgmt_ip_2_sn_map = {}
    for name, sn, mgmt_ip in prod_reached_device_info_list:
        if not sn:
            logger.warning(f"airwave device: {name} serial number is null!!")
            continue
        name_2_sn_map[name] = sn
        mgmt_ip_2_sn_map[mgmt_ip] = sn
    sn_2_name_mp = dict((v, k) for k, v in name_2_sn_map.items())

    collected_ap_sns = []
    for ap in ap_list:
        collected_ap_sns.append(ap.serial_number)
        if sn_2_status_map.get(ap.serial_number) is None:
            if serial_number := name_2_sn_map.get(ap.name):
                # decom the device has same host_name and on prod
                decomed_dev.append(DeviceNameSN(name=ap.name, serial_number=serial_number))
                # decom_dev do not include in miss_dev which need to decom again
                del sn_2_name_mp[serial_number]
            # add device which no sn in lighthouse
            add_dev.append(ap)
        elif sn_2_status_map.get(ap.serial_number) == Device.MAINTAIN:
            # ignore the device exist in lighthouse but status is maintain
            ignore_dev.append(ap)
        else:
            # handle two sn prod device change info but conflict for hostname-status or mgmt_ip-status not unique issue
            if name_conflict_serial_number := _get_sn_if_conflict_name_exist(ap, name_2_sn_map):
                # decom the device has same host_name and on prod
                decomed_dev.append(DeviceNameSN(name=ap.name, serial_number=name_conflict_serial_number))
                logger.info(
                    f"ap device sn: {name_conflict_serial_number}. "
                    f"it's hostname: {ap.name} is conflict with the currency syncing"
                    f" ap device sn: {ap.serial_number}, so it will be decomed."
                )
            mgmt_ip_conflict_serial_number = _get_sn_if_conflict_mgmt_ip_exist(ap, mgmt_ip_2_sn_map)
            if mgmt_ip_conflict_serial_number and mgmt_ip_conflict_serial_number != name_conflict_serial_number:
                # decom the device has same mgmt_ip and on prod
                ap_name = sn_2_name_mp[mgmt_ip_conflict_serial_number]
                decomed_dev.append(DeviceNameSN(name=ap_name, serial_number=mgmt_ip_conflict_serial_number))
                logger.info(
                    f"ap device sn: {mgmt_ip_conflict_serial_number}. "
                    f"it's mgmt_ip is conflict with the currency syncing"
                    f" ap device sn: {ap.serial_number}, so it will be decomed."
                )
            # all other device in the lighthouse (which not maintain) update to date
            update_dev.append(ap)

    uncollected_ap_sns = set(sn_2_name_mp.keys()) - set(collected_ap_sns)
    for sn in uncollected_ap_sns:
        miss_dev.append({"name": sn_2_name_mp[sn], "serial_number": sn})
    return add_dev, update_dev, miss_dev, decomed_dev, ignore_dev


def add_ap_device_handler(
    add_dev: list[ApOrController], loc_net_code_id_map: dict[str, int], model_pid_id_map: dict[str, int]
) -> None:
    name_and_sn_list = []
    visited_mm = []
    for dev in add_dev:
        if dev.name in settings.AIRWAVE_MM:
            if dev.name in visited_mm:
                continue
            visited_mm.append(dev.name)
        if (device_model_id := model_pid_id_map.get(dev.model)) is None:
            device_model_id = Model.objects.create(pid=dev.model, type=Model.DEVICE).id
            model_pid_id_map[dev.model] = device_model_id

        serializer = DeviceSerializer(
            data=DeviceDict(
                dev_class=dev.dev_class,
                name=dev.name,
                mgmt_ip=dev.mgmt_ip,
                status=Device.PROD,
                serial_number=dev.serial_number,
                vendor=dev.vendor,
                firmware_version=dev.firmware_version,
                mgmt_mac=dev.mgmt_mac,
            )
        )
        if not serializer.is_valid():
            logger.error(
                f"add device: {dev.name}, serial_number: {dev.serial_number} " f"failed, details: {serializer.errors}"
            )
            continue
        serializer.save(location_id=loc_net_code_id_map.get(dev.location), device_model_id=device_model_id)
        name_and_sn_list.append((dev.name, dev.serial_number))
    logger.info(f'add new device: {[{"host_name": d[0], "serial_number": d[1]} for d in name_and_sn_list]}')


def update_ap_device_handler(
    update_dev: list[ApOrController], loc_net_code_id_map: dict[str, int], model_pid_id_map: dict[str, int]
) -> None:
    updated_dev = []
    for dev in update_dev:
        if (device_model_id := model_pid_id_map.get(dev.model)) is None:
            device_model_id = Model.objects.create(pid=dev.model, type=Model.DEVICE).id
            model_pid_id_map[dev.model] = device_model_id
        fields = {
            "location_id": loc_net_code_id_map.get(dev.location),
            "dev_class": dev.dev_class,
            "name": dev.name,
            "mgmt_ip": dev.mgmt_ip,
            "status": Device.PROD,
            "device_model_id": device_model_id,
            "vendor": dev.vendor,
            "firmware_version": dev.firmware_version,
            "mgmt_mac": dev.mgmt_mac,
        }
        dev_obj = get_first_unique_ap_device(dev.serial_number)
        update_fields = {}
        for k, v in fields.items():
            if getattr(dev_obj, k) == v:
                continue
            if k == "location_id":
                update_fields.update({"location": v})
                continue
            update_fields.update({k: v})
        if update_fields:
            update_fields["last_updated"] = timezone.now()
            serializer = DeviceSerializer(instance=dev_obj, data=update_fields, partial=True)
            if serializer.is_valid():
                serializer.save()
            else:
                logger.error(
                    f"update device: {dev.name}, serial_number: {dev.serial_number} "
                    f"failed, "
                    f"details: {serializer.errors}"
                )
                continue
            updated_dev.append({"serial_number": dev_obj.serial_number, "updated_fields": update_fields})
    if updated_dev:
        logger.info(f"updated device: {updated_dev}")


def decomed_ap_device_handler(decom_dev: list[DeviceNameSN]) -> None:
    logger.warning(
        f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} These serial numbers fetched "
        f"from the Airwave cannot be found in Lighthouse. Possible reason: "
        f"Tech refresh or replacement. Devices status have been changed to "
        f"DECOM in the Lighthouse as below, please verify."
    )
    for item in decom_dev:
        dev_obj = get_first_unique_ap_device(item["serial_number"])
        dev_obj.status = Device.DECOM
        dev_obj.last_updated = timezone.now()
        dev_obj.save(update_fields=["status", "last_updated"])
        logger.warning(f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} {item}")


def ignored_ap_device_handler(ignore_dev: list[ApOrController]) -> None:
    ignored_dev = [{"dev_name": dev.name, "serial_number": dev.serial_number} for dev in ignore_dev]
    logger.info(f"Those device are ignore, no operation in lighthouse: " f"{ignored_dev}")


def miss_ap_device_handler(miss_dev: list[DeviceNameSN]) -> None:
    logger.warning(
        f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} These devices cannot be found in the "
        f"airwave. Possible reason: DECOM. Devices status have been changed "
        f"to DECOM in the Lighthouse, please verify."
    )
    for item in miss_dev:
        dev_obj = get_first_unique_ap_device(item["serial_number"])
        dev_obj.status = Device.DECOM
        dev_obj.last_updated = timezone.now()
        dev_obj.save(update_fields=["status", "last_updated"])
        logger.warning(f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} {item}")


def get_first_unique_ap_device(serial_number: str) -> Device:
    same_sn = Q(serial_number=serial_number)
    device_is_ap_or_controller = Q(dev_class__in=[Device.Aruba_LWAP, Device.Aruba_WLC])
    not_dispose_or_decom_device = ~Q(status__in=[Device.DISPOSE])
    queryset = Device.objects.filter(same_sn, device_is_ap_or_controller, not_dispose_or_decom_device)
    if queryset.count() != 1:
        logger.warning(f"serial_number: {serial_number} in db is not unique!")
    device = queryset.first()
    assert device is not None
    return device

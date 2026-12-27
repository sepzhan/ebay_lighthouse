from __future__ import annotations

import logging

from django.conf import settings
from django.db.models import QuerySet
from gns_api.clear_pass import ClearPass

from net_tools.models import InterfaceBase
from net_tools.utils.parse_tools import mac_formatter
from network.models import Device
from utils.structure import DictStrAny, EndpointInfoClearPassDict, EndpointInfoDict

logger = logging.getLogger(__name__)


class ClearPassHandler:
    clear_pass = ClearPass(
        client_secret=settings.GNS_API_SETTINGS["CLEAR_PASS"]["client_secret_for_tempdb"],
        client_id=settings.GNS_API_SETTINGS["CLEAR_PASS"]["client_id_for_tempdb"],
    )

    @classmethod
    def _get_sessions_by_switch_ip(cls, device_obj: Device) -> list[DictStrAny]:
        sessions_list = cls.clear_pass.get_sessions_by_switch_ip(device_obj.mgmt_ip)
        return sessions_list

    @classmethod
    def _get_endpoint_list_from_clearpass(
        cls, device: Device, group_name_to_support_dl: dict[str, str]
    ) -> list[EndpointInfoDict]:
        data = []
        no_group_list = []
        sessions_list = cls._get_sessions_by_switch_ip(device)
        for sess in sessions_list:
            try:
                endpoint = cls.clear_pass.get_endpoint_group_by_mac(sess["mac_address"])
            except TimeoutError:
                logger.error(f"endpoint: {sess['username']} has a timeout error when query endpoint group, skip it")
                continue
            if not endpoint:
                no_group_list.append(sess["username"])
                logger.debug(f"endpoint: {sess['username']} has no group information, skip it.")
                continue
            group_name = endpoint["attributes"].get("WiredDeviceType") or endpoint["attributes"].get("Group Name")
            if not group_name:
                no_group_list.append(sess["username"])
                logger.debug(f"endpoint: {sess['username']} has no group information, skip it.")
                continue
            endpoint_mac = mac_formatter(sess["mac_address"])
            endpoint_ip = sess.get("framedipaddress", None)
            port_description = ""
            port_status = False
            if obj := InterfaceBase.objects.filter(device_name=device.name, mac_addr=endpoint_mac).first():
                port_description = obj.description
                port_status = obj.op_status
            if group_name in group_name_to_support_dl:
                support_dl = group_name_to_support_dl[group_name]
                endpoint_info: EndpointInfoDict = {
                    "switch_port": sess["nasportid"],
                    "port_description": port_description,
                    "port_status": port_status,
                    "endpoint_type": group_name,
                    "endpoint_owner": support_dl,
                    "endpoint_name": sess["username"],
                    "endpoint_mac": endpoint_mac,
                    "endpoint_ip": endpoint_ip,
                }
                data.append(endpoint_info)
            else:
                logger.error(f"The group name: {group_name} does not existed in lighthouse db, please update")
        logger.info(f"{len(no_group_list)} endpoints has no group information, which is {no_group_list}")
        return data

    @classmethod
    def get_endpoint_infos(
        cls, devices: QuerySet[Device], group_name_to_support_dl: dict[str, str]
    ) -> tuple[list[EndpointInfoClearPassDict], list[str], list[str]]:
        no_associated_devices = []
        updated_devices = []
        all_device_endpoint_info = []
        for device in devices:
            endpoint_list = cls._get_endpoint_list_from_clearpass(device, group_name_to_support_dl)
            new_endpoint_info: EndpointInfoClearPassDict = {
                "device_name": device.name,
                "endpoint_list": endpoint_list,
            }
            if not endpoint_list:
                no_associated_devices.append(device.name)
                logger.debug(f"The device: {device.name} has no associated endpoint.")
            else:
                updated_devices.append(device.name)
                logger.debug(f"device: {device.name}, has update endpoint owner info: {endpoint_list}")
            all_device_endpoint_info.append(new_endpoint_info)
        return all_device_endpoint_info, no_associated_devices, updated_devices

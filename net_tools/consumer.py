from __future__ import annotations

import logging
import socket
from collections import defaultdict
from typing import Type

from django.conf import settings
from django.db import connection
from django.db.models import Q, QuerySet
from django.utils import timezone

from alert.consumer.consumers.consumer import LighthouseConsumer
from net_tools.interface_handler import (
    AsrIsrHandler,
    CatalystHandler,
    InterfaceHandler,
    JuniperHandler,
    NexusCommonHandler,
    SwitchHandler,
)
from net_tools.models import EndPointInfo, EndpointOwner, InterfaceBase
from net_tools.utils.parse_tools import mac_formatter
from net_tools.utils.structures import SourceInterfaceData
from network.models import Device
from utils.additional_re_for_endpoint import endpoint_match
from utils.ipam_api import IpamHandler
from utils.smart_it import SmartItHandler
from utils.structure import (
    DictStrAny,
    EndpointInfoNetBrainDict,
    EndpointMacOwnerDict,
    FullEndpointInfoDict,
)

logger = logging.getLogger(__name__)


class MacTableConsumer(LighthouseConsumer):
    def __init__(self) -> None:
        super().__init__(
            queue_name=settings.MAC_TABLE_QUEUE_NAME,
            mq_config=settings.QUICK_MAC_SEARCH_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )

    def _parser(self, mac_info: DictStrAny) -> DictStrAny:
        """set description and rename the attributes"""
        new_macs = []
        for mac_record in mac_info["mac_table"]:
            new_macs.append(
                {"port": mac_record["port"], "mac": mac_formatter(mac_record["mac"]), "vlan": mac_record["vlan"] or ""}
            )
        return {
            "dev_name": mac_info["devName"],
            "macs": new_macs,
            "update_flag": mac_info.get("update_flag", EndPointInfo.NORMAL),
        }

    def _filter(self, mac_info: DictStrAny) -> DictStrAny:
        """ignore the invalid interface"""
        new_macs = []
        for mac_record in mac_info["macs"]:
            if not isinstance(mac_record["port"], str):
                logger.error(f"Invalid interface name: {mac_record['port']},mac record info: {mac_record}")
                continue
            if SwitchHandler.should_interface_ignore(mac_record["port"]):
                continue
            new_macs.append(mac_record)
        return {"dev_name": mac_info["dev_name"], "macs": new_macs, "update_flag": mac_info["update_flag"]}

    @staticmethod
    def _handler(mac_info: DictStrAny) -> None:
        device_name = mac_info["dev_name"]
        update_flag = mac_info["update_flag"]

        # set all this device mac data is expired
        end_points = EndPointInfo.objects.filter(device_name=device_name, update_flag=update_flag)
        end_points.update(is_expired=True)
        accelerator: dict[str, dict[str, dict[str, int]]] = defaultdict(lambda: defaultdict(lambda: defaultdict(bool)))
        for ep in end_points:
            accelerator[ep.interface_name][ep.mac_addr][ep.vlan] = ep.id
        new_endpoints = []
        update_endpoint_id_list = []
        for _mac in mac_info["macs"]:
            # if endpoint data exist, set update status as latest
            # else create endpoint data and set update status as latest
            if ed_id := accelerator[_mac["port"]][_mac["mac"]][_mac["vlan"]]:
                update_endpoint_id_list.append(ed_id)
            else:
                new_endpoints.append(
                    EndPointInfo(
                        device_name=device_name,
                        interface_name=_mac["port"],
                        mac_addr=_mac["mac"],
                        vlan=_mac["vlan"],
                        is_expired=False,
                        update_flag=update_flag,
                        last_sync_time=timezone.now(),
                    )
                )
        EndPointInfo.objects.filter(id__in=update_endpoint_id_list).update(
            is_expired=False, last_sync_time=timezone.now()
        )
        EndPointInfo.objects.bulk_create(new_endpoints)

    def _on_message(self, message: DictStrAny) -> None:
        if not self._handler or not self._parser:  # type: ignore
            return
        intf_info = self._parser(message)
        if filter_func := self._filter:  # type: ignore
            if not (intf_info := filter_func(intf_info)):
                return
        self._handler(intf_info)


class ArpTableConsumer(LighthouseConsumer):
    def __init__(self) -> None:
        self.setup()
        super().__init__(
            queue_name=settings.ARP_TABLE_QUEUE_NAME,
            mq_config=settings.ENDPOINT_OWNER_SEARCH_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )

    def setup(self) -> None:
        self.switch_devices = self._filter_switch_devices()
        self.interface_queryset = self._get_interface_queryset()
        self.existed_macs = self._get_existed_clear_pass_macs()

    @staticmethod
    def _get_condition(init_iter: list[Q]) -> Q:
        condition = init_iter[0]
        for cond in init_iter[1:]:
            condition = condition | cond
        return condition

    def _get_nontrunk_qs(self, queryset: QuerySet[EndPointInfo]) -> QuerySet[EndPointInfo]:
        endpoint_list = queryset.filter().values_list("device_name", "interface_name")
        endpoint_iter = [Q(device_name=tup[0], name=tup[1]) for tup in endpoint_list]
        endpoint_condition = self._get_condition(endpoint_iter)
        trunk_list = InterfaceBase.objects.filter(Q(description__icontains="trunk"), endpoint_condition).values_list(
            "device_name", "name"
        )
        nontrunk_list = list(set(endpoint_list).difference(set(trunk_list)))
        if nontrunk_list:
            nontrunk_iter = [Q(device_name=tup[0], interface_name=tup[1]) for tup in nontrunk_list]
            nontrunk_condition = self._get_condition(nontrunk_iter)
            nontrunk_queryset = queryset.filter(nontrunk_condition).all()
            return nontrunk_queryset
        return EndPointInfo.objects.none()

    def _get_with_owner_endpoint_list(
        self,
        mac_to_device: list[dict[str, str]],
        switch_devices: list[str],
        interface_queryset: QuerySet[InterfaceBase],
        mac_to_endpoint_info: EndpointMacOwnerDict,
    ) -> EndpointInfoNetBrainDict:
        with_owner_endpoint_list: list[FullEndpointInfoDict] = []
        mac_addr = mac_to_endpoint_info["endpoint_mac"]

        for obj in mac_to_device:
            if obj["mac_addr"] != mac_addr:
                continue
            device_name = obj["device_name"]
            interface_name = obj["interface_name"]
            if interface_desc_and_op_status := self._get_interface_desc_and_status(
                interface_queryset, device_name, interface_name
            ):
                interface_description, op_status = interface_desc_and_op_status
            else:
                interface_description, op_status = "", False
            if device_name in switch_devices:
                data = {
                    "device_name": device_name,
                    "switch_port": interface_name,
                    "port_description": interface_description,
                    "port_status": op_status,
                    "endpoint_name": mac_to_endpoint_info["endpoint_name"],
                    "endpoint_mac": mac_to_endpoint_info["endpoint_mac"],
                    "endpoint_ip": mac_to_endpoint_info["endpoint_ip"],
                    "endpoint_owner": mac_to_endpoint_info["endpoint_owner"],
                    "endpoint_type": mac_to_endpoint_info["endpoint_type"],
                    "platform": mac_to_endpoint_info["platform"],
                }
                with_owner_endpoint_list.append(data)  # type: ignore
        logger.info(f"mac_addr: {mac_addr}, with_owner_endpoint_list: {with_owner_endpoint_list}")
        return {"endpoint_mac": mac_addr, "endpoint_list": with_owner_endpoint_list}

    @staticmethod
    def _filter_switch_devices() -> list[str]:
        switch_queryset = Device.objects.filter(
            dev_class__in=Device.SWITCH, status__in=(Device.PROD, Device.MAINTAIN)
        ).values("name")
        switch_devices = [item["name"] for item in switch_queryset]
        return switch_devices

    @staticmethod
    def _get_interface_queryset() -> QuerySet[InterfaceBase]:
        interface_queryset = InterfaceBase.objects.all().values("device_name", "name", "description", "op_status")
        return interface_queryset  # type: ignore

    @staticmethod
    def _get_existed_clear_pass_macs() -> list[str]:
        mac_querysets = EndpointOwner.objects.filter(platform=EndpointOwner.CLEARPASS).values("endpoint_mac")
        existed_macs = [item["endpoint_mac"] for item in mac_querysets]
        return existed_macs

    @staticmethod
    def _get_interface_desc_and_status(
        interface_queryset: QuerySet[InterfaceBase], device_name: str, interface_name: str
    ) -> tuple[str, bool] | None:
        for item in interface_queryset:
            if device_name == item["device_name"] and interface_name == item["name"]:
                interface_description, op_status = item["description"], item["op_status"]
                return interface_description, op_status
        return None

    def _get_endpoint_owner_info(self, arp_table: list[DictStrAny]) -> list[EndpointMacOwnerDict]:
        endpoint_mac_ip_names = []
        no_endpoint_name_info_list: list[EndpointMacOwnerDict] = []
        no_endpoint_type_list = []
        for item in arp_table:
            _mac = item["mac"]
            _ip = item["ip"]
            try:
                endpoint_name = socket.gethostbyaddr(_ip)[0].lower()
            except socket.herror:
                endpoint_type = IpamHandler.get_vlan_name(_ip)
                no_endpoint_name_info_list.append(
                    {
                        "endpoint_mac": _mac,
                        "endpoint_ip": _ip,
                        "endpoint_name": EndpointOwner.UNKNOWN,
                        "endpoint_owner": EndpointOwner.UNKNOWN,
                        "endpoint_type": endpoint_type,
                        "platform": EndpointOwner.IPAM,
                    }
                )
                if endpoint_type == EndpointOwner.UNKNOWN:
                    no_endpoint_type_list.append(item)
                continue
            endpoint_mac_ip_names.append({"endpoint_mac": _mac, "endpoint_ip": _ip, "endpoint_name": endpoint_name})
        # logger.info(f"These ip in {no_endpoint_name_info_list} can't be resolved, we will ignore these mac endpoint")
        new_endpoint_mac_ip_names: list[list[dict[str, str]]] = [
            endpoint_mac_ip_names[index : index + 150] for index in range(0, len(endpoint_mac_ip_names), 150)
        ]
        updated_endpoint_from_smartit = self._format_info_from_smartit(endpoint_mac_ip_names, new_endpoint_mac_ip_names)
        updated_endpoint_from_legacy = self._get_info_from_legacy_table(
            endpoint_mac_ip_names, updated_endpoint_from_smartit, no_endpoint_type_list
        )
        updated_endpoint_from_legacy.extend(no_endpoint_name_info_list)
        return updated_endpoint_from_legacy

    def _get_info_from_legacy_table(
        self,
        endpoint_mac_ip_names: list[dict[str, str]],
        with_mac_endpoint_info_list: list[EndpointMacOwnerDict],
        no_endpoint_type_list: list[dict[str, str]],
    ) -> list[EndpointMacOwnerDict]:
        # first: find endpoint that no response, second: find endpoint that response owner is null
        # merge all the data together, and then look it up in the legacy table
        get_result_endpoint = [
            {
                "endpoint_mac": item["endpoint_mac"],
                "endpoint_ip": item["endpoint_ip"],
                "endpoint_name": item["endpoint_name"],
            }
            for item in with_mac_endpoint_info_list
        ]
        no_owner_endpoint = [item for item in endpoint_mac_ip_names if item not in get_result_endpoint]
        endpoint_info_from_legacy_table = []
        for with_mac_item in with_mac_endpoint_info_list:
            if not with_mac_item["endpoint_owner"]:
                no_owner_endpoint.append(
                    {
                        "endpoint_mac": with_mac_item["endpoint_mac"],
                        "endpoint_ip": with_mac_item["endpoint_ip"],
                        "endpoint_name": with_mac_item["endpoint_name"],
                    }
                )
            else:
                endpoint_info_from_legacy_table.append(with_mac_item)
        for item in no_owner_endpoint:
            logger.info(
                f"SmartIT get owner info failed, hostname: {item['endpoint_name']}, we will try to find in legacy table"
            )
            if not (res := endpoint_match(item["endpoint_name"])):
                endpoint_type = IpamHandler.get_vlan_name(item["endpoint_ip"])
                endpoint_info_from_legacy_table.append(
                    {
                        "endpoint_mac": item["endpoint_mac"],
                        "endpoint_ip": item["endpoint_ip"],
                        "endpoint_name": item["endpoint_name"],
                        "endpoint_owner": EndpointOwner.UNKNOWN,
                        "endpoint_type": endpoint_type,
                        "platform": EndpointOwner.IPAM,
                    }
                )
                if endpoint_type == EndpointOwner.UNKNOWN:
                    no_endpoint_type_list.append({"mac": item["endpoint_mac"], "ip": item["endpoint_ip"]})
                continue
            res.update({"endpoint_mac": item["endpoint_mac"], "endpoint_ip": item["endpoint_ip"]})
            endpoint_info_from_legacy_table.append(res)  # type: ignore
        logger.info(f"These arps cannot query endpoint_type: {no_endpoint_type_list}")
        return endpoint_info_from_legacy_table

    @staticmethod
    def _format_info_from_smartit(
        endpoint_mac_ip_names: list[dict[str, str]], new_endpoint_mac_ip_names: list[list[dict[str, str]]]
    ) -> list[EndpointMacOwnerDict]:
        smartit_result = []
        for item in new_endpoint_mac_ip_names:
            result = SmartItHandler.get_endpoint_info(item)
            for res in result:
                smartit_result.append(res)
        updated_endpoint_from_smartit: list[EndpointMacOwnerDict] = []
        for res_item in smartit_result:
            format_item: EndpointMacOwnerDict = {
                "endpoint_mac": "Unknown",
                "endpoint_ip": "Unknown",
                "endpoint_name": res_item["Name"],
                "endpoint_owner": res_item["Owner_contact"],
                "endpoint_type": res_item["Primary Capability"],
                "platform": EndpointOwner.SMARTIT,
            }
            for mac_ip_name in endpoint_mac_ip_names:
                if format_item["endpoint_name"] == mac_ip_name["endpoint_name"]:
                    format_item.update(
                        {"endpoint_mac": mac_ip_name["endpoint_mac"], "endpoint_ip": mac_ip_name["endpoint_ip"]}
                    )
                    updated_endpoint_from_smartit.append(format_item)
                    break
        return updated_endpoint_from_smartit

    @staticmethod
    def _check_and_update_ip_for_clearpass(mac_ip_list: list[dict[str, str]]) -> None:
        for mac_ip in mac_ip_list:
            _mac = mac_ip["mac"]
            _ip = mac_ip["ip"]
            if EndpointOwner.objects.filter(endpoint_mac=_mac, endpoint_ip=_ip).exists():
                continue
            EndpointOwner.objects.filter(endpoint_mac=_mac).update(endpoint_ip=_ip)

    def _parser(self, arp_info: DictStrAny) -> list[DictStrAny]:
        """add reverse DNS of ip to get hostname
        arp_info = {'devName': 'datura-a', 'arp_table': [
        {'mac': '9418.828A.3D74', 'ip': '10.238.52.11'}]}
        """
        new_arp_table = [{"mac": mac_formatter(item["mac"]), "ip": item["ip"]} for item in arp_info["arp_table"]]
        return new_arp_table

    def _filter(self, arp_table: list[DictStrAny]) -> list[DictStrAny]:
        """skip the MACs existed in ClearPass and do update ipaddress for no ip data from ClearPass"""
        existed_arp_table = [item for item in arp_table if item["mac"] in self.existed_macs]
        self._check_and_update_ip_for_clearpass(existed_arp_table)
        logger.info(f"These arp info: {existed_arp_table} is existed in ClearPass and will be skipped.")
        final_arp_table = [item for item in arp_table if item not in existed_arp_table]
        return final_arp_table

    def _handler(self, arp_table: list[DictStrAny]) -> None:
        macs_list = [item["mac"] for item in arp_table]
        macs_query_set = (
            EndPointInfo.objects.filter(is_expired=False, mac_addr__in=macs_list)
            .values("mac_addr", "device_name", "interface_name")
            .distinct()
        )
        if not macs_query_set:
            logger.info(f"These macs: {macs_list} has no info in EndPointInfo table")
            return
        nontrunk_queryset = self._get_nontrunk_qs(macs_query_set)  # type: ignore
        mac_to_device = list(nontrunk_queryset)
        with_mac_endpoint_info_list = self._get_endpoint_owner_info(arp_table)
        mac_to_endpoint_dict = {item["endpoint_mac"]: item for item in with_mac_endpoint_info_list}
        for item in arp_table:
            _mac = item["mac"]
            _ip = item["ip"]
            if _mac not in mac_to_endpoint_dict:
                continue
            mac_to_endpoint_info = mac_to_endpoint_dict[_mac]
            endpoint_info = self._get_with_owner_endpoint_list(
                mac_to_device, self.switch_devices, self.interface_queryset, mac_to_endpoint_info  # type: ignore
            )
            if not endpoint_info["endpoint_list"]:
                logger.info(f"The mac address: {_mac} does not find the corresponding endpoint information.")
            EndpointOwner.do_update_for_netbrain(endpoint_info)

    def _on_message(self, message: DictStrAny) -> None:
        if not self._handler or not self._parser:  # type: ignore
            return
        intf_info = self._parser(message)
        if filter_func := self._filter:  # type: ignore
            if not (intf_info := filter_func(intf_info)):
                return
        self._handler(intf_info)


class InterfaceTableConsumer(LighthouseConsumer):
    SWITCH = "switch"

    def __init__(self) -> None:
        super().__init__(
            queue_name=settings.INTERFACE_TABLE_QUEUE_NAME,
            mq_config=settings.QUICK_MAC_SEARCH_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )
        self.type_handler_mapping: dict[str, Type[InterfaceHandler]] = {self.SWITCH: SwitchHandler}

    @classmethod
    def get_device_type(cls, message: SourceInterfaceData) -> str:
        # Backward compatible
        try:
            return message["device_type"]
        except KeyError:
            import traceback

            logger.warning(
                f"No device type is specified: {message}, "
                f"details: {traceback.format_exc()}, "
                f"device type will be default 'switch' "
            )
            return cls.SWITCH

    def on_message(self, message: SourceInterfaceData) -> None:  # type: ignore[override]
        if not connection.in_atomic_block:
            # close connection if connection is timeout
            connection.close_if_unusable_or_obsolete()

        if (device_type := self.get_device_type(message)) is None:
            return
        try:
            handler = self.type_handler_mapping[device_type]
        except KeyError:
            import traceback

            logger.error(f"No handler for this device type: {device_type}, " f"details: {traceback.format_exc()}")
        else:
            handler.do_handle(message)

    def install_handler(self, device_type: str, handler: Type[InterfaceHandler]) -> None:
        self.type_handler_mapping[device_type] = handler


interface_table_consumer = InterfaceTableConsumer()
interface_table_consumer.install_handler("juniper", JuniperHandler)
interface_table_consumer.install_handler("catalyst9k", CatalystHandler)
interface_table_consumer.install_handler("catalyst3k", CatalystHandler)
interface_table_consumer.install_handler("catalyst4k", CatalystHandler)
interface_table_consumer.install_handler("asr9k", AsrIsrHandler)
interface_table_consumer.install_handler("isr4k", AsrIsrHandler)
interface_table_consumer.install_handler("nexus3k", NexusCommonHandler)
interface_table_consumer.install_handler("nexus9k", NexusCommonHandler)
interface_table_consumer.install_handler("nexus9272q", NexusCommonHandler)

mac_table_consumer = MacTableConsumer()

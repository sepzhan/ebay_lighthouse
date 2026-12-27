from __future__ import annotations

import logging
import re
from datetime import datetime, timedelta

from django.conf import settings
from gns_api.exception import IncidentTicketNumberIsNotCorrect
from gns_api.snow import (
    CORP_NETOPS,
    INCIDENT_TICKET_INIT_INCIDENT_CLASS,
    INCIDENT_TICKET_INIT_STATE,
    LIGHTHOUSE_CALLER,
    LIGHTHOUSE_REPORTER,
    RESTORE,
    SNow,
)

from alert.models import Event
from alert.utils.api import fetch_device
from alert.utils.structures import IncidentTicketInfoDict
from net_tools.models import InterfaceBase
from net_tools.utils.parse_tools import parse_related_interfaces
from utils.exception import CrNumberHaveNotDateError
from utils.structure import DictStrAny

logger = logging.getLogger(__name__)


class SNowHandler:
    snow = SNow()

    suffix_2_type_mapping: dict[str, dict[str, str | None]] = {
        "-br": {"type": "router", "sub_type": "border_router"},
        "-er": {"type": "router", "sub_type": "egress_router"},
        "-wr": {"type": "router", "sub_type": "wan_router"},
        "-ca": {"type": "switch", "sub_type": "access_switch"},
        "-da": {"type": "switch", "sub_type": "data_switch"},
        "-cd": {"type": "switch", "sub_type": "distribution_switch"},
        "-dd": {"type": "switch", "sub_type": "distribution_switch"},
        "-cc": {"type": "switch", "sub_type": "core_switch"},
        "-lc": {"type": "switch", "sub_type": "core_switch"},
        "-dc": {"type": "switch", "sub_type": "core_switch"},
        "-a": {"type": "firewall", "sub_type": "firewall"},
        "-b": {"type": "firewall", "sub_type": "firewall"},
        "-westeu": {"type": "firewall", "sub_type": "firewall"},
        "-eastus": {"type": "firewall", "sub_type": "firewall"},
        "-ts": {"type": "server", "sub_type": "terminal_server"},
    }
    FAN_TRAY = "Fan Tray"
    POWER_SUPPLY = "Power Supply"
    CPU = "CPU"
    INTERFACE = "Interface"
    TRUNK = "TRUNK"
    TRANS = "TRANS"
    BR = "Border Router"
    ER = "Egress Router"
    WR = "Wan Router"
    AS = "Access Switch"
    DS_DA = "Data Switch"
    DS_CD_OR_DD = "Distribution Switch"
    CS = "Core Switch"
    FW = "Firewall"
    TS = "Terminal Server"
    PP_CIRCUIT = "3PP Circuit"
    AP = "Access Point"
    CONNECTIVITY = "Connectivity"
    IT = "Interface Transceiver"
    MODULE = "Module"
    DT = "Device Temperature"
    MEMORY = "Memory"
    IE = "Interface Errors"
    QOS = "QoS"
    SNMP = "SNMP"
    ISP = "ISP"
    WAN = "WAN"
    LAN = "LAN"
    UNKNOWN = "Unknown"

    @classmethod
    def create_incident_and_assign_ticket(cls, user_name: str, event: Event) -> str:
        info: IncidentTicketInfoDict = cls._generate_create_incident_ticket_info(user_name, event)
        logger.info(f"before create incident ticket, incident_ticket_info:{info}")
        body = settings.GNS_API_SETTINGS["SNow"]["request_body_mapping"]["create_incident_ticket"](info)
        incident_ticket_t_id = cls.snow.create_incident_ticket(body)
        return incident_ticket_t_id

    @classmethod
    def _generate_create_incident_ticket_info(cls, user_name: str, event: Event) -> IncidentTicketInfoDict:
        create_info: IncidentTicketInfoDict = {
            "short_description": cls._get_incident_ticket_summary(event),
            "description": cls._get_incident_ticket_description(event),
            "state": INCIDENT_TICKET_INIT_STATE,
            "requester": user_name,
            "reported_by": LIGHTHOUSE_REPORTER,
            "assignment_group": CORP_NETOPS,
            "assigned_to": user_name,
            "incident_class": INCIDENT_TICKET_INIT_INCIDENT_CLASS,
            "category": RESTORE,
            "cat": cls._get_category(event),
            "type": cls._get_type(event),
            "subtype": cls._get_subtype(event),
            "cis": [event.hostname],
            "workstream": CORP_NETOPS,
        }
        return create_info

    @classmethod
    def create_incident_ticket_by_event(cls, event: Event) -> str:
        info: IncidentTicketInfoDict = cls._generate_create_incident_ticket_info(LIGHTHOUSE_CALLER, event)
        body = settings.GNS_API_SETTINGS["SNow"]["request_body_mapping"]["create_incident_ticket"](info)
        incident_ticket_t_id = cls.snow.create_incident_ticket(body)
        return incident_ticket_t_id

    @staticmethod
    def _get_incident_ticket_summary(event: Event) -> str:
        return f"{event.hostname} -- {event.brief}"[:100]

    @staticmethod
    def _get_incident_ticket_description(event: Event) -> str:
        return event.message

    @classmethod
    def is_incident_ticket_num_validate(cls, incident_ticket_num: str) -> bool:
        try:
            cls.snow.get_incident_ticket_number(f"number={incident_ticket_num}")
        except IncidentTicketNumberIsNotCorrect:
            return False
        return True

    @classmethod
    def is_incident_ticket_tid_validate(cls, incident_ticket_t_id: str) -> bool:
        try:
            cls.snow.get_incident_ticket_number(f"x_ebay_message_bus_msb_transaction_id={incident_ticket_t_id}")
        except IncidentTicketNumberIsNotCorrect:
            return False
        return True

    @classmethod
    def get_incident_ticket_number(cls, incident_ticket_t_id: str) -> str:
        incident_ticket_number = cls.snow.get_incident_ticket_number(
            f"x_ebay_message_bus_msb_transaction_id={incident_ticket_t_id}"
        )
        return incident_ticket_number

    @classmethod
    def get_start_and_end_datetime_by_cr(cls, cr_number: str) -> tuple[str, str]:
        try:
            response = cls.snow.get_change_request(f"number={cr_number}")
            start_date = response["result"][0]["start_date"]
            end_date = response["result"][0]["end_date"]
            if not end_date:
                duration = response["result"][0]["x_ebay_change_mgmt_change_duration"]
                time_delta_list = duration.split()
                time_dict = {
                    time_delta_list[i + 1].lower(): int(time_delta_list[i]) for i in range(0, len(time_delta_list), 2)
                }
                start_datetime = datetime.strptime(start_date, "%Y-%m-%d %H:%M:%S")
                time_delta = timedelta(
                    days=time_dict.get("days", 0),
                    hours=time_dict.get("hours", 0),
                    minutes=time_dict.get("minutes", 0),
                    seconds=time_dict.get("seconds", 0),
                )
                end_date = (start_datetime + time_delta).strftime("%Y-%m-%d %H:%M:%S")
            return start_date, end_date
        except TypeError:
            raise CrNumberHaveNotDateError

    @classmethod
    def _get_category(cls, _: Event) -> str:
        return CORP_NETOPS

    @classmethod
    def _get_type(cls, _: Event) -> str:
        return RESTORE

    @classmethod
    def _get_suffix(cls, dev_name: str) -> str:
        pattern = "-[a-z]+"
        if suffixs := re.findall(pattern, dev_name):
            return suffixs[0]
        return ""

    @classmethod
    def _get_subtype(cls, event: Event) -> str:  # pylint: disable=too-many-return-statements disable=too-many-branches
        event_type = event.brief
        power_supply_type = [
            "HW Status:Power Supply Failure",
            "Environment:Chassis power supply Failure",
            "HW Status:FW Power supply failure",
        ]
        cpu_type = ["HW Usage:CPU High Utilization", "HW Usage:FW MP CPU Utilization"]
        firewall_type = ["Mgmt:FW HA Status Changed", "Mgmt:FW Lost Active Panorama Connection"]
        connectivity_type = [
            "Connectivity:Lighthouse cannot reach out the device",
            "Mgmt:ICMP Unreachable",
            "Mgmt:Device is not responding to Ping or SNMP requests",
        ]
        module_type = ["HW Status:FRU not good", "HW Status:FRU Poweroff", "HW Status:FRU removed"]
        memory_type = ["HW Usage:High Memory Utilization", "HW Usage:Management Memory Utilization"]
        if event_type == "HW Status:Fan Tray Failure":
            return cls.FAN_TRAY
        if event_type in power_supply_type:
            return cls.POWER_SUPPLY
        if event_type in cpu_type:
            return cls.CPU
        if event_type in firewall_type:
            return cls.FW
        if event_type == "IPSLA:jitter or packet loss":
            return cls.PP_CIRCUIT
        if event_type == "HW Status:AP Down":
            return cls.AP
        if event_type in connectivity_type:
            return cls.CONNECTIVITY
        if event_type == "HW Status:DOM Power not good":
            return cls.IT
        if event_type in module_type:
            return cls.MODULE
        if event_type == "HW Status:Temperature High":
            return cls.DT
        if event_type in memory_type:
            return cls.MEMORY
        if event_type == "Interface:Interface Packet Error Rate High":
            return cls.IE
        if event_type == "QoS-Drop-High":
            return cls.QOS
        if event_type == "Mgmt:Lost Ping and SNMP Response":
            return cls.SNMP
        if event_type == "Interface:Not Trunking":
            return cls.TRUNK

        suffix = cls._get_suffix(event.hostname)
        device_sub_type = cls.suffix_2_type_mapping.get(suffix, {"sub_type": None})["sub_type"]
        based_on_device_type = [
            "Mgmt:Device Reboot",
            "HA:HA Status Changed",
            "HW Status:Unit Lost",
            "HW:Device just rebooted",
            "Mgmt:Device No Response",
            "Redundency Status:HSRP Status is not good",
        ]
        if event_type in based_on_device_type and device_sub_type == "border_router":
            return cls.BR
        if event_type in based_on_device_type and device_sub_type == "egress_router":
            return cls.ER
        if event_type in based_on_device_type and device_sub_type == "wan_router":
            return cls.WR
        if event_type in based_on_device_type and device_sub_type == "access_switch":
            return cls.AS
        if event_type in based_on_device_type and device_sub_type == "data_switch":
            return cls.DS_DA
        if event_type in based_on_device_type and device_sub_type == "distribution_switch":
            return cls.DS_CD_OR_DD
        if event_type in based_on_device_type and device_sub_type == "core_switch":
            return cls.CS
        if event_type in based_on_device_type and device_sub_type == "firewall":
            return cls.FW
        if event_type in based_on_device_type and device_sub_type == "terminal_server":
            return cls.TS

        based_on_interface_type = [
            "Interface:Port Flap",
            "Interface:Interface status changed",
            "Interface:Interface Admin Down",
            "Interface:Interface High Utilization",
            "Interface:Interface Operation Down",
            "Interface:Interface Error Disable",
            "Interface:Potential Dead Link",
            "Interface:Interface Link Flapping",
        ]
        device = fetch_device(hostname=event.hostname)
        if not device:
            return cls.LAN
        related_interfaces, interface_desc = parse_related_interfaces(event.extra, event.brief, device)
        if not related_interfaces:
            return cls.LAN
        interface_device = related_interfaces.split(",")[-1].split(":")[0]
        interface_name = related_interfaces.split(",")[-1].split(":")[1]
        interface_obj = InterfaceBase.objects.filter(device_name=interface_device, name=interface_name).first()
        if not interface_obj:
            return cls.LAN
        if event_type in based_on_interface_type and interface_obj.layer == InterfaceBase.L2:
            if interface_obj.l2_type == InterfaceBase.TRUNK:
                return cls.TRUNK
            return cls.INTERFACE
        if event_type in based_on_interface_type and interface_obj.layer == InterfaceBase.L3:
            return cls.TRANS

        based_on_circuit_type = [
            "Routing:BGP Peer state not established",
            "Routing:OSPF neighbor Status not full",
            "Smoke-Ping-Alert",
        ]
        if event_type in based_on_circuit_type and not related_interfaces:
            return cls.LAN
        if event_type in based_on_circuit_type and device.network_code == "osp":
            return cls.PP_CIRCUIT
        if event_type in based_on_circuit_type and (
            interface_desc.startswith("ISP-") or interface_desc.startswith("PHY-ISP-")
        ):
            return cls.ISP
        location = interface_obj.location or ""
        if (
            event_type in based_on_circuit_type
            and (
                interface_desc.startswith("HUB-")
                or interface_desc.startswith("PHY-HUB-")
                or interface_desc.startswith("TRANS-")
                or interface_desc.startswith("PHY-TRANS-")
            )
            and (location not in interface_desc.split(":")[0])
        ):
            return cls.WAN
        if event_type in based_on_circuit_type and (
            interface_desc.startswith("TRANS-") or interface_desc.startswith("PHY-TRANS-")
        ):
            return cls.TRANS
        return cls.UNKNOWN

    @classmethod
    def get_cr_coordinator(cls, cr_number: str) -> str:
        response = cls.snow.get_change_request(f"number={cr_number}")
        if not (result := response["result"]):
            logger.warning(
                f"Please confirm whether the CR number:{cr_number} is correct, "
                f"we cannot find the relevant coordinator information"
            )
            return str()
        coordinator = result[0]["assigned_to"]
        return coordinator

    @classmethod
    def get_endpoint_info(cls, endpoint_mac_ip_names: list[dict[str, str]]) -> list[DictStrAny]:
        endpoint_name_str = ",".join([f'"{item["endpoint_name"].split(".")[0]}"' for item in endpoint_mac_ip_names])
        data = cls.snow.get_asset_details_by_passing_endpoint_name(endpoint_name_str)
        real_data = [item["values"] for item in data]
        return real_data

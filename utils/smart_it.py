from __future__ import annotations

import logging
import re

from gns_api.exception import IncidentTicketNumberIsNotCorrect
from gns_api.smart_it import LIGHTHOUSE, LIGHTHOUSE_FLOW, SmartIt

from alert.models import Event
from alert.utils.structures import IncidentTicketInfoDict
from utils.exception import CrNumberHaveNotDateError
from utils.structure import DictStrAny

logger = logging.getLogger(__name__)


class SmartItHandler:  # remove in next version
    smart_it = SmartIt()

    # suffix_2_type_mapping: dict[str, dict[str, str | None]] = {
    #     "-br": {"type": "router", "sub_type": "border_router"},
    #     "-er": {"type": "router", "sub_type": "egress_router"},
    #     "-wr": {"type": "router", "sub_type": "wan_router"},
    #     "-ca": {"type": "switch", "sub_type": "access_switch"},
    #     "-da": {"type": "switch", "sub_type": "data_switch"},
    #     "-cd": {"type": "switch", "sub_type": "distribution_switch"},
    #     "-dd": {"type": "switch", "sub_type": "distribution_switch"},
    #     "-cc": {"type": "switch", "sub_type": "core_switch"},
    #     "-lc": {"type": "switch", "sub_type": "core_switch"},
    #     "-dc": {"type": "switch", "sub_type": "core_switch"},
    #     "-a": {"type": "firewall", "sub_type": "firewall"},
    #     "-b": {"type": "firewall", "sub_type": "firewall"},
    #     "-westeu": {"type": "firewall", "sub_type": "firewall"},
    #     "-eastus": {"type": "firewall", "sub_type": "firewall"},
    # }
    # CONNECTIVITY = "Connectivity"
    # NETWORK = "Network"
    # AP = "Access Point"
    # WIFI = "WiFi"
    # SF_TRANSCEIVER = "SFP transceiver"
    # FAN_TRAY_UNIT = "Fan Tray unit"
    # POWER_SUPPLY_UNIT = "Power supply unit"
    # HTS = "Hardware Temperature Sensor"
    # BR = "Border"
    # ER = "egress"
    # FW = "firewall"
    # WR = "WAN"
    # AS = "Access Switch"
    # DS_DA = "Data Switch"
    # DS_CD_OR_DD = "Distribution Swicth"
    # CSS = "Core Switch"
    # CS = "Core Switch"
    # CIRCUIT = "Circuit"
    # LAN = "LAN"
    # UNKNOWN = "unknown"
    #
    # @classmethod
    # def create_incident_and_assign_ticket(cls, user_name: str, login_id: int, event: Event) -> str:
    #     incident_ticket_info: IncidentTicketInfoDict = cls._generate_incident_ticket_info(event)
    #     logger.info(f"before create incident ticket, incident_ticket_info:{incident_ticket_info}")
    #     incident_ticket_no = cls.smart_it.create_incident_ticket(**incident_ticket_info, caller=LIGHTHOUSE)
    #     cls.smart_it.change_assignee_ticket_status(incident_ticket_no, user_name, login_id)
    #     return incident_ticket_no
    #
    # @classmethod
    # def is_incident_ticket_num_validate(cls, incident_ticket_num: str) -> bool:
    #     try:
    #         cls.smart_it.get_incident_ticket_status(incident_ticket_num)
    #     except IncidentTicketNumberIsNotCorrect:
    #         return False
    #     return True
    #
    # @classmethod
    # def get_start_and_end_datetime_by_cr(cls, cr_number: str) -> tuple[str, str]:
    #     try:
    #         (start_datetime, end_datetime) = cls.smart_it.query_start_and_end_date_by_cr(cr_number)
    #         start_datetime = "".join([start_datetime[:-2], ":00"])
    #         end_datetime = "".join([end_datetime[:-2], ":00"])
    #         return start_datetime, end_datetime
    #     except TypeError:
    #         raise CrNumberHaveNotDateError
    #
    # @classmethod
    # def create_incident_ticket_by_event(cls, event: Event) -> (str):
    #     incident_ticket_info: IncidentTicketInfoDict = cls._generate_incident_ticket_info(event)
    #     return cls.smart_it.create_incident_ticket(**incident_ticket_info, caller=LIGHTHOUSE_FLOW)
    #
    # @classmethod
    # def _generate_incident_ticket_info(cls, event: Event) -> IncidentTicketInfoDict:
    #     info: IncidentTicketInfoDict = {
    #         "summary": cls._get_incident_ticket_summary(event),
    #         "description": cls._get_incident_ticket_description(event),
    #         "tier_1": cls._get_tier_1(event),
    #         "tier_2": "",
    #         "tier_3": "",
    #     }
    #     if (tier_3 := cls._get_tier_3(event)) == cls.UNKNOWN:
    #         info["tier_2"] = cls.CONNECTIVITY
    #         info["tier_3"] = cls.CIRCUIT
    #     else:
    #         info["tier_2"] = cls._get_tier_2(event)
    #         info["tier_3"] = tier_3
    #     return info
    #
    # @staticmethod
    # def _get_incident_ticket_summary(event: Event) -> str:
    #     return f"{event.hostname} -- {event.brief}"[:100]
    #
    # @staticmethod
    # def _get_incident_ticket_description(event: Event) -> str:
    #     return event.message
    #
    # @classmethod
    # def is_user_belong_group(cls, login_id: int, group_id: int) -> bool:
    #     return cls.smart_it.is_user_belong_group(login_id, group_id)
    #
    # @classmethod
    # def _get_tier_1(cls, _: Event) -> str:
    #     return cls.NETWORK
    #
    # @classmethod
    # def _get_tier_2(cls, event: Event) -> str:
    #     alert_type = event.brief
    #     if alert_type in ["Routing:BGP Peer state not established", "Routing:OSPF neighbor Status not full"]:
    #         return cls.CONNECTIVITY
    #     if alert_type == "HW Status:AP Down":
    #         return cls.AP
    #     suffix = cls._get_suffix(event.hostname)
    #     tier_2 = cls.suffix_2_type_mapping.get(suffix, {"type": cls.CONNECTIVITY})["type"]
    #     assert tier_2 is not None
    #     if tier_2 == "firewall" and ("Interface:" in alert_type or alert_type == "Mgmt:Device No Response"):
    #         return "Router"
    #     if tier_2 == "firewall" and alert_type != "HW Status:FW Power supply failure":
    #         return cls.CONNECTIVITY
    #     return tier_2.capitalize()
    #
    # @classmethod
    # def _get_suffix(cls, dev_name: str) -> str:
    #     pattern = "-[a-z]+"
    #     if suffixs := re.findall(pattern, dev_name):
    #         return suffixs[0]
    #     return ""
    #
    # @classmethod
    # def _get_tier_3(cls, event: Event) -> str:  # pylint: disable=too-many-return-statements disable=too-many-branches
    #     event_type = event.brief
    #     suffix = cls._get_suffix(event.hostname)
    #     device_type = cls.suffix_2_type_mapping.get(suffix, {"type": None})["type"]
    #     device_sub_type = cls.suffix_2_type_mapping.get(suffix, {"sub_type": None})["sub_type"]
    #     switch_and_router = ["switch", "router"]
    #     if event_type == "HW Status:DOM Power not good" and device_type in switch_and_router:
    #         return cls.SF_TRANSCEIVER
    #     if event_type == "HW Status:Fan Tray Failure" and device_type in switch_and_router:
    #         return cls.FAN_TRAY_UNIT
    #     if (event_type == "HW Status:FW Power supply failure" and device_type in ["firewall"]) or (
    #         event_type in "HW Status:Power Supply Failure" and device_type in switch_and_router
    #     ):
    #         return cls.POWER_SUPPLY_UNIT
    #     if event_type == "HW Status:Temperature High" and device_type in switch_and_router:
    #         return cls.HTS
    #     if (
    #         "Interface:" in event_type or event_type == "Mgmt:Device No Response"
    #     ) and device_sub_type == "border_router":
    #         return cls.BR
    #     if (
    #         "Interface:" in event_type or event_type == "Mgmt:Device No Response"
    #     ) and device_sub_type == "egress_router":
    #         return cls.ER
    #     if ("Interface:" in event_type or event_type == "Mgmt:Device No Response") and device_sub_type == "firewall":
    #         return cls.FW
    #     if ("Interface:" in event_type or event_type == "Mgmt:Device No Response") and device_sub_type == "wan_router":
    #         return cls.WR
    #     if (
    #         "Interface:" in event_type or event_type == "Mgmt:Device No Response"
    #     ) and device_sub_type == "access_switch":
    #         return cls.AS
    #     if ("Interface:" in event_type or event_type == "Mgmt:Device No Response") and device_sub_type == "data_switch":
    #         return cls.DS_DA
    #     if (
    #         "Interface:" in event_type or event_type == "Mgmt:Device No Response"
    #     ) and device_sub_type == "distribution_switch":
    #         return cls.DS_CD_OR_DD
    #     if ("Interface:" in event_type or event_type == "Mgmt:Device No Response") and device_sub_type == "core_switch":
    #         return cls.CSS
    #     if event_type == "Redundency Status:HSRP Status is not good" and device_sub_type == "distribution_switch":
    #         return cls.DS_CD_OR_DD
    #     if event_type == "Redundency Status:HSRP Status is not good" and device_sub_type == "core_switch":
    #         return cls.CS
    #     if event_type == "Routing:BGP Peer state not established":
    #         return cls.CIRCUIT
    #     if event_type == "Routing:OSPF neighbor Status not full":
    #         return cls.LAN
    #     if event_type == "HW Status:AP Down":
    #         return cls.WIFI
    #
    #     return cls.UNKNOWN

    @classmethod
    def get_endpoint_info(cls, endpoint_mac_ip_names: list[dict[str, str]]) -> list[DictStrAny]:
        endpoint_name_str = ",".join([f'"{item["endpoint_name"].split(".")[0]}"' for item in endpoint_mac_ip_names])
        data = cls.smart_it.get_asset_details_by_passing_endpoint_name(endpoint_name_str)
        real_data = [item["values"] for item in data]
        return real_data

    # @classmethod
    # def get_cr_coordinator(cls, cr_number: str) -> str:
    #     if not (result := cls.smart_it.get_cr_coordinator(infrastructure_change_id=cr_number)):
    #         logger.warning(
    #             f"Please confirm whether the CR number:{cr_number} is correct, "
    #             f"we cannot find the relevant coordinator information"
    #         )
    #         return str()
    #     coordinator = result[0]["values"]["ASLOGID"]
    #     return coordinator

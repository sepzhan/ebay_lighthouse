from __future__ import annotations

import logging
import re
from abc import ABC, abstractmethod

from django.utils import timezone

from net_tools.models import InterfaceBase as Ib
from net_tools.utils.parse_tools import layer_formatter, mac_formatter
from net_tools.utils.structures import Interface, InterfaceData, SourceInterfaceData

logger = logging.getLogger(__name__)


class InterfaceHandler(ABC):
    @classmethod
    def do_handle(cls, message: SourceInterfaceData) -> None:
        try:
            intf_info = cls.do_parse(message)
        except Exception:
            import traceback

            logger.error(f"Parser error when parse: {message}, " f"Details: {traceback.format_exc()}")
            return
        if not (intf_info := cls.do_filter(intf_info)):
            return
        cls.do_update(intf_info)

    @classmethod
    @abstractmethod
    def do_parse(cls, intf_info: SourceInterfaceData) -> InterfaceData:
        ...

    @classmethod
    @abstractmethod
    def do_filter(cls, intf_info: InterfaceData) -> InterfaceData:
        ...

    @classmethod
    def do_update(cls, intf_info: InterfaceData) -> None:

        device_name = intf_info["dev_name"]
        update_flag = intf_info["update_flag"]

        # set all this device interface data is expired
        Ib.objects.filter(device_name=device_name, update_flag=update_flag).update(is_expired=True)
        create_interfaces = []
        for interface in intf_info["interfaces"]:
            # if interface exist, set is_expired as False
            update_fields = {
                "is_expired": False,
                "description": interface["description"],
                "mac_addr": interface["mac_addr"],
                "ip_addr": interface["ip_addr"],
                "op_status": interface["op_status"],
                "ad_status": interface["ad_status"],
                "layer": interface["layer"],
                "module": interface["module"],
                "type": interface["type"],
                "l2_type": interface["l2_type"],
                "speed": interface["speed"],
                "duplex": interface["duplex"],
                "location": interface["location"],
                "vlan_list": interface["vlan_list"],
            }
            objs = Ib.objects.filter(device_name=device_name, name=interface["name"], update_flag=update_flag).all()
            if len(objs) == 0:
                # add interface to create_interfaces
                create_interfaces.append(
                    Ib(**update_fields, update_flag=update_flag, device_name=device_name, name=interface["name"])
                )
            else:
                Ib.objects.filter(id=objs[0].id).update(**update_fields, last_updated=timezone.now())

        # if create list has item
        if create_interfaces:
            Ib.objects.bulk_create(create_interfaces)
        # delete all expired
        Ib.objects.filter(device_name=device_name, update_flag=update_flag, is_expired=True).delete()


class SwitchHandler(InterfaceHandler):
    @classmethod
    def do_parse(cls, intf_info: SourceInterfaceData) -> InterfaceData:
        """
        parse ad_status and op_status from status
        ignore the interface which is not downstream interface
        :param intf_info:
        :return:
        """
        new_interfaces: list[Interface] = []
        for intf in intf_info["interface-table"]:
            interface: Interface = {}  # type: ignore
            interface["name"] = intf["name"]
            interface["description"] = intf["description"] or ""
            status = (intf["status"] or "").split("/")
            if len(status) == 2:
                interface["ad_status"] = "up" in status[0]
                interface["op_status"] = "up" in status[1]
            else:
                interface["ad_status"] = False
                interface["op_status"] = False
            interface["mac_addr"] = mac_formatter(intf["mac"])
            interface["ip_addr"] = intf.get("ip")

            # below code is for interface feature
            interface["layer"] = Ib.L2
            interface["module"] = intf.get("module")

            interface["type"] = Ib.PHYSICAL
            if intf_info.get("update_flag") == Ib.PORTCHANNEL:
                interface["type"] = Ib.LOGICAL
            # pylint: disable=W0511
            # fixme l2_type pennding
            interface["l2_type"] = None
            # interface['l2_type'] = (
            #     Ib.ACCESS if intf.get("l2_type") == Ib.ACCESS else Ib.TRUNK)
            interface["speed"] = intf.get("speed")
            interface["duplex"] = intf.get("duplex")
            interface["vlan_list"] = intf.get("vlan_list")
            interface["location"] = intf_info["devName"].split("-")[0]

            new_interfaces.append(interface)
        return {
            "dev_name": intf_info["devName"],
            "interfaces": new_interfaces,
            "update_flag": intf_info.get("update_flag", Ib.NORMAL),
        }

    @staticmethod
    def should_interface_ignore(interface_name: str) -> bool:
        """ignore the interface which is not downstream interface"""
        regexes = [
            re.compile("^GigabitEthernet"),
            re.compile("^TenGigabitEthernet"),
            re.compile("^Ethernet"),
            re.compile("^Po"),
        ]

        if not any(regex.match(interface_name) for regex in regexes):
            logger.debug(f"interface: {interface_name} is ignored")
            return True

        # if re.match('TRUNK-\w+-\w+(-\w+)?', interface['description']):
        #     logger.debug(f'interface: {interface["name"]}, '
        #                  f'description: {interface["description"]} is ignored')
        #     return True
        return False

    @classmethod
    def do_filter(cls, intf_info: InterfaceData) -> InterfaceData:
        """ignore the invalid interface"""
        new_interfaces = []
        for i in intf_info["interfaces"]:
            if cls.should_interface_ignore(i["name"]):
                continue
            new_interfaces.append(i)
        return {
            "dev_name": intf_info["dev_name"],
            "interfaces": new_interfaces,
            "update_flag": intf_info["update_flag"],
        }


class JuniperHandler(InterfaceHandler):
    @classmethod
    def do_parse(cls, intf_info: SourceInterfaceData) -> InterfaceData:
        """
        combine duplex/config_duplex and speed/config_speed
        :return:
        """
        new_interfaces = []
        for intf in intf_info["interface-table"]:
            interface: Interface = {}  # type: ignore
            interface["name"] = intf["name"]
            interface["description"] = intf["description"] or ""
            status = (intf["status"] or "").split("/")
            if len(status) == 2:
                interface["ad_status"] = "up" in status[0]
                interface["op_status"] = "up" in status[1]
            else:
                interface["ad_status"] = False
                interface["op_status"] = False
            interface["mac_addr"] = mac_formatter(intf["mac"])
            interface["ip_addr"] = intf.get("ip")

            # below code is for interface feature
            interface["layer"] = layer_formatter(intf.get("layer", Ib.L2), intf_info["devName"], interface["name"])

            if interface["layer"] == Ib.L2:
                interface["l2_type"] = Ib.TRUNK if intf.get("l2_type") == "trunk" else Ib.ACCESS
                interface["vlan_list"] = intf.get("vlan") or None
            else:
                interface["l2_type"] = None
                interface["vlan_list"] = None

            interface["location"] = intf_info["devName"].split("-")[0]
            # modile is not decide yet
            interface["module"] = intf.get("module") or None
            interface["type"] = Ib.LOGICAL if intf.get("type") == "logical" else Ib.PHYSICAL
            # only physical device has speed&duplex
            interface["speed"] = None
            interface["duplex"] = None
            if interface["type"] == Ib.PHYSICAL:
                interface["speed"] = "/".join([intf["speed"] or "auto", intf["config_speed"] or "auto"])
                interface["duplex"] = "/".join([intf["duplex"] or "auto", intf["config_duplex"] or "auto"])

            new_interfaces.append(interface)
        return {
            "dev_name": intf_info["devName"],
            "interfaces": new_interfaces,
            "update_flag": intf_info.get("update_flag", Ib.MIX),
        }

    @classmethod
    def do_filter(cls, intf_info: InterfaceData) -> InterfaceData:
        """ignore the invalid interface"""
        return intf_info


class CatalystHandler(InterfaceHandler):
    @classmethod
    def do_parse(cls, intf_info: SourceInterfaceData) -> InterfaceData:
        """
        parse ad_status and op_status from status
        ignore the interface which is not downstream interface
        :param intf_info:
        :return:
        """
        new_interfaces = []
        for intf in intf_info["interface-table"]:
            interface: Interface = {}  # type: ignore
            interface["name"] = intf["name"]
            interface["description"] = intf["description"] or ""
            status = (intf["status"] or "").split("/")
            if len(status) == 2:
                interface["ad_status"] = "up" in status[0]
                interface["op_status"] = "up" in status[1]
            else:
                interface["ad_status"] = False
                interface["op_status"] = False
            interface["mac_addr"] = mac_formatter(intf["mac"])
            interface["ip_addr"] = intf.get("ip")

            # below code is for interface feature
            # if ip exist then L3 else L2
            interface["layer"] = layer_formatter(intf["layer"], intf_info["devName"], interface["name"])
            # module is not decide yet
            interface["module"] = intf.get("module")
            interface["l2_type"] = intf["l2_type"]
            interface["vlan_list"] = intf.get("vlan")
            interface["location"] = intf_info["devName"].split("-")[0]
            interface["type"] = intf["type"]
            interface["speed"] = "/".join([str(intf["speed"]), str(intf["config_speed"])])
            interface["duplex"] = "/".join([str(intf["duplex"]), str(intf["config_duplex"])])

            new_interfaces.append(interface)
        return {
            "dev_name": intf_info["devName"],
            "interfaces": new_interfaces,
            "update_flag": intf_info.get("update_flag", Ib.MIX),
        }

    @classmethod
    def do_filter(cls, intf_info: InterfaceData) -> InterfaceData:
        """ignore the invalid interface"""
        return intf_info


AsrIsrHandler = CatalystHandler


class NexusCommonHandler(InterfaceHandler):
    @classmethod
    def do_parse(cls, intf_info: SourceInterfaceData) -> InterfaceData:
        new_interfaces = []
        for intf in intf_info["interface-table"]:
            interface: Interface = {}  # type: ignore
            interface["name"] = intf["name"]
            interface["description"] = intf["description"] or ""
            interface["mac_addr"] = mac_formatter(intf["mac"])
            interface["layer"] = layer_formatter(intf["layer"], intf_info["devName"], interface["name"])
            interface["vlan_list"] = intf.get("vlan") or None
            # status
            status = (intf["status"] or "").split("/")
            if len(status) == 2:
                interface["ad_status"] = "up" in status[0]
                interface["op_status"] = "up" in status[1]
            else:
                interface["ad_status"] = False
                interface["op_status"] = False
            interface["mac_addr"] = mac_formatter(intf["mac"])
            interface["ip_addr"] = intf.get("ip")

            interface["l2_type"] = intf.get("l2_type") or None  # l2 type
            interface["location"] = intf_info["devName"].split("-")[0]

            interface["module"] = intf.get("module") or None  # modile is not decide yet
            interface["type"] = intf["type"]
            interface["speed"] = "/".join([intf["speed"] or "", intf["config_speed"] or ""])
            interface["duplex"] = "/".join([intf["duplex"] or "", intf["config_duplex"] or ""])
            new_interfaces.append(interface)
        return {
            "dev_name": intf_info["devName"],
            "interfaces": new_interfaces,
            "update_flag": intf_info.get("update_flag", Ib.MIX),
        }

    @classmethod
    def do_filter(cls, intf_info: InterfaceData) -> InterfaceData:
        """ignore the invalid interface"""
        return intf_info

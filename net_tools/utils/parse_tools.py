import logging
import re

from django.conf import settings
from django.core.cache import cache
from gns_api.netbrain import NetBrain

from alert.utils.structures import Device
from net_tools.models import ExtraInterfaceMap, InterfaceBase

logger = logging.getLogger(__name__)

SPECIAL_INTERFACE1 = ["hsci", "tunnel"]
SPECIAL_INTERFACE2 = ["Mg0/RSP0/CPU0/0", "Mg0/RSP0/CPU0/1"]


def mac_formatter(mac: str) -> str:
    try:
        for symbol in [".", "-", ":"]:
            mac = "".join(mac.split(symbol))
        mac_after_format = ":".join([mac[:2], mac[2:4], mac[4:6], mac[6:8], mac[8:10], mac[10:12]])
    except Exception:
        return mac or ""
    return mac_after_format.upper()


def layer_formatter(layer: str | None, dev_name: str, interface_name: str) -> str | None:
    if not layer:
        logger.warning(f"{dev_name}--{interface_name} layer format error, layer is invalid: {layer}")
        layer = ""
    elif layer not in [InterfaceBase.L2, InterfaceBase.L3]:
        logger.error(f"{dev_name}--{interface_name} layer format error, layer is invalid: {layer}")
        layer = ""
    return layer


#  relate_interfaces -> device_name:interface_name
def related_interfaces_formatter(related_interfaces: str, device_name: str, interface_name: str) -> str:
    return (
        f"{related_interfaces},{device_name}:{interface_name}"
        if related_interfaces
        else f"{device_name}:{interface_name}"
    )


def get_interface_from_related_interfaces(related_interfaces: str) -> tuple[str, str, str, str]:
    neighbor_device_name, neighbor_interface_name = "", ""
    if "," not in related_interfaces:
        device_name, interface_name = related_interfaces.split(":")
    else:
        local_interface, neighbor_interface = related_interfaces.split(",")
        device_name, interface_name = local_interface.split(":")
        neighbor_device_name, neighbor_interface_name = neighbor_interface.split(":")
    return device_name, interface_name, neighbor_device_name, neighbor_interface_name


def _get_special_lh_interface(alert_extra: str) -> list[str] | None:
    if alert_extra in SPECIAL_INTERFACE1:
        return [alert_extra]
    for i in SPECIAL_INTERFACE2:
        if i in alert_extra:
            return ["MgmtEth0/RSP0/CPU0/" + i[-1]]
    return None


def _get_special1_lh_interface(alert_extra: str) -> list[str] | None:
    zabbix_interface_name = re.findall(r"\S+\s*\S+ Lane \d+", alert_extra)[0]
    zabbix_interface_name = zabbix_interface_name.replace(" ", "")
    extra_format = re.findall(r"[^0-9]+", zabbix_interface_name)[0]
    interface_num1 = zabbix_interface_name.split(extra_format)[1].replace("Lane", "/")
    interface_num2 = re.findall(r"\d+/\d+", alert_extra)[0]
    interface_format_qs = ExtraInterfaceMap.objects.filter(extra_format=extra_format).values("interface_format")
    if interface_format_qs:
        lh_interface_name1 = [i["interface_format"] + interface_num1 for i in interface_format_qs]
        lh_interface_name2 = [i["interface_format"] + interface_num2 for i in interface_format_qs]
        lh_interface_name_list = lh_interface_name1 + lh_interface_name2
        return lh_interface_name_list
    return None


def _get_normal_lh_interface(alert_extra: str) -> list[str] | None:
    zabbix_interface_name = re.findall(r"\S+\d", alert_extra)[0]
    extra_format = re.findall(r"[^0-9]+", zabbix_interface_name)[0]
    interface_num = zabbix_interface_name.split(extra_format)[1]
    interface_format_qs = ExtraInterfaceMap.objects.filter(extra_format=extra_format).values("interface_format")
    if interface_format_qs:
        lh_interface_name_list = [i["interface_format"] + interface_num for i in interface_format_qs]
        return lh_interface_name_list
    return None


def get_lh_interface(alert_extra: str) -> list[str] | None:
    try:
        if re.findall(r"(\d+\.){3}\d+", alert_extra):
            return None
        if re.findall(r"\S+\s*\S+ Lane \d+", alert_extra):
            lh_special1_interface_list = _get_special1_lh_interface(alert_extra)
            return lh_special1_interface_list
        if lh_special_interface_list := _get_special_lh_interface(alert_extra):
            return lh_special_interface_list
        if lh_normal_interface_list := _get_normal_lh_interface(alert_extra):
            return lh_normal_interface_list
        logger.error(f"This interface format:{alert_extra} does not exist in the ExtraInterfaceMap table")
    except Exception:
        import traceback

        logger.error(f"Appeared error: {traceback.format_exc()}，alert_extra: {alert_extra}")
    return None


def _parse_related_interfaces_for_bgp_or_ospf_alert(extra: str) -> tuple[str, str]:
    interface_qs = InterfaceBase.objects.filter(ip_addr=extra).values(
        "device_name", "name", "is_maintain", "description"
    )
    if not interface_qs:
        logger.info(f"ip address:{extra} is not in the interface table")
        return "", ""
    if interface_qs.count() > 1:
        logger.error(f"ip address:{extra} have multiple results, please check the database")
        return "", ""
    interface = interface_qs.get()
    interface_desc = interface["description"] or ""
    interface_dict = {
        "device_name": interface["device_name"],
        "name": interface["name"],
        "is_maintain": interface["is_maintain"],
    }
    cache.set(key=f"interface_info:{extra}", value=interface_dict, timeout=15)
    return related_interfaces_formatter("", interface["device_name"], interface["name"]), interface_desc


def _parse_related_interfaces_for_interface_alert(extra: str, device: Device) -> tuple[str, str]:
    if extra in settings.IRREGULAR_EXTRA:
        logger.info(f"Alert extra:{extra} is irregular")
        return "", ""
    lh_interface_names = get_lh_interface(extra)
    if not lh_interface_names:
        return "", ""
    interface_qs = InterfaceBase.objects.filter(device_name=device.hostname, name__in=lh_interface_names).values(
        "device_name", "name", "is_maintain", "description"
    )
    if not interface_qs:
        return "", ""
    if interface_qs.count() > 1:
        logger.warning(f"{device.hostname}--{lh_interface_names} have multiple results, please check the database")
    interface = interface_qs.first()
    if interface is None:
        return "", ""
    interface_desc = interface["description"] or ""
    interface_dict = {
        "device_name": interface["device_name"],
        "name": interface["name"],
        "is_maintain": interface["is_maintain"],
    }
    cache.set(key=f"interface_info:{extra}", value=interface_dict, timeout=15)
    related_interfaces = related_interfaces_formatter("", device.hostname, interface["name"])
    neighbor_device_name, neighbor_interface_name = NetBrain.get_neighbor_interface(device.hostname, interface["name"])
    if neighbor_device_name and neighbor_interface_name:
        related_interfaces = related_interfaces_formatter(
            related_interfaces, neighbor_device_name, neighbor_interface_name
        )
    return related_interfaces, interface_desc


def parse_related_interfaces(extra: str, brief: str, device: Device) -> tuple[str, str]:
    related_interfaces, interface_desc = "", ""
    if brief in [settings.BGP_PEER_STATE_NOT_ESTABLISHED, settings.OSPF_NEIGHBOR_STATUS_NOT_FULL]:
        related_interfaces, interface_desc = _parse_related_interfaces_for_bgp_or_ospf_alert(extra)
    elif brief in settings.INTERFACE_ALERT_LIST:
        related_interfaces, interface_desc = _parse_related_interfaces_for_interface_alert(extra, device)
    return related_interfaces, interface_desc

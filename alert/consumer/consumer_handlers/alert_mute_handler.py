import logging

from django.conf import settings
from django.core.cache import cache

from net_tools.models import InterfaceBase
from net_tools.utils.parse_tools import get_interface_from_related_interfaces
from network.models import Device as NetworkDevice

from ...models import AlertMuteRule, Event
from ...utils.const import MAINTAIN
from ...utils.structures import Alert
from .handler import Handler

logger = logging.getLogger(__name__)


class AlertMuteHandler(Handler[Alert]):
    def __init__(self) -> None:
        self.handler_methods = [
            self.handle_non_prod_alert,
            self.handle_mute_list_alert,
            self.handle_mute_bgp_alert,
            self.handle_interface_mute_alert,
        ]

    def handle(self, alert: Alert) -> Alert:
        for handler_method in self.handler_methods:
            alert = handler_method(alert)
        return alert

    @staticmethod
    def handle_non_prod_alert(alert: Alert) -> Alert:
        if alert["device"].device_status == MAINTAIN:
            alert["severity"] = Event.HARMLESS
            logger.info(
                f'alert:{alert} is from device:{alert["device"].hostname} '
                f'which status is {alert["device"].device_status} but prod, '
                f"so severity change into 'harmless'"
            )
        return alert

    @staticmethod
    def handle_mute_list_alert(alert: Alert) -> Alert:
        if AlertMuteRule.is_alert_blocked(alert):
            alert["severity"] = Event.HARMLESS
            logger.info(f"alert:{alert} is blocked by the alert mute rule, " f"so severity change into 'harmless'")
        return alert

    @staticmethod
    def handle_mute_bgp_alert(alert: Alert) -> Alert:
        logger.info("start mute bgp alert handling")
        if alert["brief"] in [settings.BGP_PEER_STATE_NOT_ESTABLISHED, settings.OSPF_NEIGHBOR_STATUS_NOT_FULL]:
            interface_info = cache.get(f"interface_info:{alert['extra']}")
            if not interface_info:
                return alert
            if isinstance(interface_info, dict) and interface_info.get("is_maintain"):
                alert["severity"] = Event.HARMLESS
                logger.info(
                    f"alert:{alert} -- peer device: {interface_info['device_name']} "
                    f"peer interface:{interface_info['name']} "
                    f"which status is maintain, "
                    f"so severity change into 'harmless'"
                )
            elif NetworkDevice.objects.filter(name=interface_info["device_name"], status=MAINTAIN):
                alert["severity"] = Event.HARMLESS
                logger.info(
                    f"alert:{alert} -- peer device: {interface_info['device_name']} "
                    f"which status is maintain, "
                    f"so severity change into 'harmless'"
                )
        return alert

    @classmethod
    def handle_interface_mute_alert(cls, alert: Alert) -> Alert:
        logger.info("start run handle_interface_mute_alert")
        # Check whether it is an Interface Alert
        if alert["brief"] not in settings.INTERFACE_ALERT_LIST:
            return alert
        logger.info(f"Alert:{alert} belongs to Interface Alert")
        # Check whether related_interfaces is None
        if not alert["related_interfaces"]:
            logger.info(f"Alert:{alert}.related_interfaces is None，so skip mute")
            return alert
        (
            device_name,
            interface_name,
            neighbor_device_name,
            neighbor_interface_name,
        ) = get_interface_from_related_interfaces(alert["related_interfaces"])
        interface_info = cache.get(f"interface_info:{alert['extra']}")
        # Determine whether the interface is 'maintain'. If not, continue to determine its peer port
        if isinstance(interface_info, dict) and interface_info.get("is_maintain"):
            alert["severity"] = Event.HARMLESS
            logger.info(
                f"alert:{alert} is from device:{device_name} "
                f"interface:{interface_name} "
                f"which status is maintain, "
                f"so severity change into 'harmless'"
            )
        elif neighbor_device_name and neighbor_interface_name:
            alert = cls.handle_peer_interface_mute_alert(alert, neighbor_device_name, neighbor_interface_name)
        return alert

    @staticmethod
    def handle_peer_interface_mute_alert(
        alert: Alert, neighbor_device_name: str, neighbor_interface_name: str
    ) -> Alert:
        if NetworkDevice.objects.filter(name=neighbor_device_name, status=MAINTAIN):
            alert["severity"] = Event.HARMLESS
            logger.info(
                f'alert:{alert} is from device:{alert["device"].hostname}.'
                f"peer device: {neighbor_device_name}"
                f"which status is maintain, "
                f"so severity change into 'harmless'"
            )
        elif InterfaceBase.objects.filter(
            device_name=neighbor_device_name, name=neighbor_interface_name, is_maintain=True
        ):
            alert["severity"] = Event.HARMLESS
            logger.info(
                f'alert:{alert} is from device:{alert["device"].hostname}.'
                f"peer interface: {neighbor_device_name}--{neighbor_interface_name}"
                f"which status is maintain, "
                f"so severity change into 'harmless'"
            )
        return alert

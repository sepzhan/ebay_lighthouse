from __future__ import annotations

import ipaddress
import logging
from typing import Optional

from django.conf import settings
from django.db.models import Q, QuerySet

from alert.utils.structures import Alert, Device
from network.models import Device as DeviceModel

from ...models import Event
from ...utils.const import Aruba_WLC
from .handler import Handler

logger = logging.getLogger(__name__)


class AlertAssociationHandler(Handler[Alert]):
    def __init__(self) -> None:
        self.handler_methods = [self.handle_bgp_peer_alert, self.handle_issued_controller_downstream_ap_down_alert]

    def handle(self, alert: Alert) -> Alert:
        for handler_method in self.handler_methods:
            alert = handler_method(alert)
        return alert

    @staticmethod
    def _get_peer_ip(ip_add: str) -> str:
        ip_address = ipaddress.IPv4Network(f"{ip_add}/30", strict=False)
        if ip_add == str(ip_address[1]):
            return str(ip_address[2])
        return str(ip_address[1])

    @staticmethod
    def _get_bgp_peer_unresolve_event(peer_ip: str) -> Event | None:
        return Event.objects.filter(
            Q(extra=peer_ip), Q(brief=settings.BGP_PEER_STATE_NOT_ESTABLISHED), ~Q(operation_status=Event.RESOLVED)
        ).first()

    @classmethod
    def handle_bgp_peer_alert(cls, alert: Alert) -> Alert:
        if alert["brief"] != settings.BGP_PEER_STATE_NOT_ESTABLISHED:
            logger.info(f'alert type: {alert["brief"]} is not {settings.BGP_PEER_STATE_NOT_ESTABLISHED}')
            return alert

        peer_ip = cls._get_peer_ip(alert["extra"])
        logger.info(f'alert {alert["extra"]} peer ip: {peer_ip}')

        if event := cls._get_bgp_peer_unresolve_event(peer_ip):
            logger.info(
                f"alert: {alert} whose peer same type event exists, "
                f"so it will be aggregated into its peer's event: {event.id})"
            )
            alert["device"] = Device("", event.network_code, event.hostname, event.device_status, "", "", "", "")
            alert["extra"] = peer_ip
        return alert

    @staticmethod
    def _get_controller_unresolve_event(controller_name: str) -> Optional[Event]:
        return Event.objects.filter(
            ~Q(operation_status__in=[Event.RESOLVED, Event.CLOSED]), hostname=controller_name
        ).first()

    @classmethod
    def handle_issued_controller_downstream_ap_down_alert(cls, alert: Alert) -> Alert:
        if alert["brief"] != settings.AP_DOWN_ALERT_TYPE:
            logger.debug(f'alert type: {alert["brief"]} is not {settings.AP_DOWN_ALERT_TYPE}')
            return alert

        if alert["device"].type == Aruba_WLC:
            logger.debug(f'alert is from controller: {alert["device"].hostname}')
            return alert

        if not (controller_name := alert["device"].controller_name):
            logger.debug(f'ap: {alert["device"].hostname} has no upstream controller info')
            return alert

        logger.info(f'ap: {alert["device"].hostname} upstream controller: {controller_name}')

        if event := cls._get_controller_unresolve_event(controller_name):
            logger.info(
                f"alert: {alert} whose controller is on maintained status, "
                f"so it will be aggregated into its controller's event: {controller_name})"
            )
            alert["device"] = Device(
                "", event.network_code, event.hostname, event.device_status, DeviceModel.Aruba_WLC, "", "", ""
            )
        return alert

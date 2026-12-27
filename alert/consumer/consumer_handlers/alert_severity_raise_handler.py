import logging

from alert.utils.api import fetch_device

from ...models import Event
from ...utils.const import MAINTAIN, PROD, Aruba_WLC
from ...utils.structures import Alert
from .handler import Handler

logger = logging.getLogger(__name__)


class AlertSeverityRaiseHandler(Handler[Alert]):
    def __init__(self) -> None:
        self.handler_methods = [
            self.handle_wlc_ap_down_alert,
        ]

    def handle(self, alert: Alert) -> Alert:
        for handler_method in self.handler_methods:
            alert = handler_method(alert)
        return alert

    @staticmethod
    def handle_wlc_ap_down_alert(alert: Alert) -> Alert:
        logger.info("start run handle_wlc_ap_down_alert")
        if alert["brief"] != "HW Status:AP Down":
            return alert
        if fetch_device(hostname=alert["device"].hostname, dev_classes=(Aruba_WLC,), states=(PROD,)):
            alert["severity"] = Event.CRITICAL
            logger.info(
                f'alert:{alert} is from device:{alert["device"].hostname} '
                f"which dev_class is Aruba WLC, "
                f"so severity raise into 'critical'"
            )
        logger.info("finish run handle_wlc_ap_down_alert")
        return alert

import logging
from typing import Any

from alert.consumer.consumer_filters.filter import Filter
from alert.utils.structures import Alert
from network.models import Device

logger = logging.getLogger(__name__)


class ApDownAlertFilter(Filter[Alert]):
    def filter(self, alert: Alert, **kwargs: Any) -> Alert | None:
        if alert["brief"] != "HW Status:AP Down":
            return alert

        ap_obj = Device.objects.filter(name=alert["device"].hostname).first()
        uplink_hostname = ap_obj.uplink_hostname if ap_obj else None
        if uplink_hostname is None:
            logger.info(f"alert:{alert} uplink switch is None, so keep handle this alert.")
            return alert

        uplink_switch = Device.objects.filter(name=uplink_hostname).first()
        if uplink_switch and uplink_switch.status == Device.MAINTAIN:
            logger.info(f"alert:{alert} uplink switch: {uplink_hostname} is 'Maintain', " f"so ignore this alert.")
            return None
        return alert

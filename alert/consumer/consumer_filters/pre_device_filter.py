import logging
from typing import Any

from alert.consumer.consumer_filters.filter import Filter
from alert.utils.structures import Alert

from ...utils.const import PRE_PROD

logger = logging.getLogger(__name__)


class PreProdFilter(Filter[Alert]):
    def filter(self, alert: Alert, **kwargs: Any) -> Alert | None:
        if alert["device"].device_status == PRE_PROD:
            logger.info(
                f'alert:{alert} is from device:{alert["device"].hostname} '
                f'which status is {alert["device"].device_status}, '
                f"so ignore this alert."
            )
            return None
        return alert

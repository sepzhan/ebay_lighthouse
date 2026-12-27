import logging
import re
from typing import Any

from alert.consumer.consumer_filters.filter import Filter
from alert.utils.structures import Alert

logger = logging.getLogger(__name__)


class LBCertFilter(Filter[Alert]):
    def filter(self, alert: Alert, **kwargs: Any) -> Alert | None:
        pattern = re.compile(r"^.*[02468]$")
        if alert["brief"].endswith("Certificate about to expire") and pattern.findall(alert["device"].hostname):
            logger.info(f"alert:{alert} that hosts are duplicated, so ignore this alert.")
            return None
        return alert

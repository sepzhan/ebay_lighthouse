import logging
from typing import Any

from alert.consumer.consumer_filters.filter import Filter
from alert.utils.structures import Alert

logger = logging.getLogger(__name__)


class RecoveredFilter(Filter[Alert]):
    def filter(self, alert: Alert, **kwargs: Any) -> Alert | None:
        if alert["recovered"] == "yes":
            logger.info(f"alert:{alert} is recovered alert, so ignore this alert.")
            return None
        return alert

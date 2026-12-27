import json
import logging
import time
from typing import Any

from django.conf import settings

from alert.models import Event
from alert.utils.structures import AlertFromLighthouse, AlertStatus, Severity
from common.const import LIGHTHOUSE_SOURCE_NAME, NOT_RECOVERED
from utils.mq import MQClient

logger = logging.getLogger(__name__)


def create_alert(
    text: str,
    tags: dict[str, Any],
    hostname: str,
    severity: Severity = Event.WARNING,
    status: AlertStatus = "1",
    _from: str = LIGHTHOUSE_SOURCE_NAME,
) -> AlertFromLighthouse:
    alert: AlertFromLighthouse = {
        "status": status,
        "from": _from,
        "text": text,
        "tags": tags,
        "hostname": hostname,
        "create_time": time.time(),
        "severity": severity,
    }
    return alert


def send_alert(alert: AlertFromLighthouse) -> None:
    client = MQClient(settings.ALERT_QUEUE_NAME, settings.ALERT_CONSUMER_MQ_CONFIG)
    client.publish(json.dumps(alert))
    client.close()
    logger.info(f"send alert: {alert}")

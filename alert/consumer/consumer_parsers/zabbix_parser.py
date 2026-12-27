import datetime
import logging
from operator import itemgetter

from django.utils import timezone

from common.const import ZABBIX_SOURCE_NAME
from net_tools.utils.parse_tools import parse_related_interfaces

from ...models import Event, EventTag
from ...utils.api import fetch_device
from ...utils.structures import Alert, MessageFromDiffPlatform, OriginalAlert
from .parser import Parser

logger = logging.getLogger(__name__)


class ZabbixParser(Parser[Alert]):
    def parse_host(self, message: MessageFromDiffPlatform) -> str | None:
        if (message.get("tags", {}).get("class") == "HW Status") and (
            message.get("tags", {}).get("detail") == "AP Down"
        ):
            return message["tags"].get("device_name")
        return message.get("hostname")

    def parse(self, message: MessageFromDiffPlatform) -> Alert | None:  # type: ignore[override]
        severity, text, create_time, status, alert_tags = itemgetter(
            "severity", "text", "create_time", "status", "tags"
        )(message)
        host = self.parse_host(message)
        device = fetch_device(hostname=host)
        if device is None:
            logger.warning(f"device does not exist: {host}")
            return None

        alert_tags = alert_tags.copy()
        # extra is interface name
        extra = alert_tags.get("variable", "")
        # alert classification
        if "detail" in alert_tags:
            brief = ":".join([alert_tags.get("class", ""), alert_tags.get("detail", "")])
        else:
            brief = Event.UNCLASSIFIED
        console = Event.NETOPS
        # alert tags
        tag_names = []
        for tag_name, value in alert_tags.items():
            if value == "true":
                tag_names.append(tag_name)
        if Event.NETSEC in tag_names:
            console = Event.NETSEC
        elif Event.GPVPN in tag_names:
            console = Event.GPVPN
        tags = EventTag.filter_by_name_or_create(tag_names)
        # alert time
        time = timezone.make_aware(datetime.datetime.fromtimestamp(create_time))
        # alert recovered status
        recovered = Event.NOT_RECOVERED
        if status == "0":
            recovered = Event.RECOVERED
        related_interfaces, _ = parse_related_interfaces(extra, brief, device)
        original_alert = OriginalAlert(
            device=device,
            severity=severity,
            message=text,
            brief=brief,
            console=console,
            alert_source=ZABBIX_SOURCE_NAME,
            time=time,
            recovered=recovered,
            extra=extra,
            tags=tags,
            related_interfaces=related_interfaces,
        )
        return Alert(
            device=device,
            severity=severity,
            message=text,
            brief=brief,
            console=console,
            alert_source=ZABBIX_SOURCE_NAME,
            time=time,
            recovered=recovered,
            extra=extra,
            tags=tags,
            original_alert=original_alert,
            original_message=message,
            related_interfaces=related_interfaces,
        )

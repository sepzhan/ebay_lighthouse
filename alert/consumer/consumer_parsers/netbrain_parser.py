import datetime
import logging
from operator import itemgetter

from django.utils import timezone

from common.const import NETBRAIN_SOURCE_NAME
from net_tools.utils.parse_tools import parse_related_interfaces

from ...models import Event, EventTag
from ...utils.api import fetch_device
from ...utils.structures import Alert, MessageFromDiffPlatform, OriginalAlert
from .parser import Parser

logger = logging.getLogger(__name__)


class NetbrainParser(Parser[Alert]):
    def parse(self, message: MessageFromDiffPlatform) -> Alert | None:  # type: ignore[override]
        host, severity, text, create_time, alert_tags = itemgetter(
            "hostname", "severity", "text", "create_time", "tags"
        )(message)
        extra = message.get("variable", "")
        severity = severity.lower()
        device = fetch_device(hostname=host)
        if device is None:
            logger.warning(f"device does not exist: {host}")
            return None
        console = Event.NETOPS
        # alert tags
        tag_names = []
        for tag_name, value in alert_tags.items():
            if value is True:
                tag_names.append(tag_name)
        if Event.NETSEC in tag_names:
            console = Event.NETSEC
        tags = EventTag.filter_by_name_or_create(tag_names)
        # alert time
        time = timezone.make_aware(datetime.datetime.fromtimestamp(create_time))
        brief = alert_tags.get("class", Event.UNCLASSIFIED)
        related_interfaces, _ = parse_related_interfaces(extra, brief, device)
        original_alert = OriginalAlert(
            device=device,
            severity=severity,
            message=text,
            brief=brief,
            console=console,
            alert_source=NETBRAIN_SOURCE_NAME,
            time=time,
            recovered=Event.NOT_RECOVERED,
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
            alert_source=NETBRAIN_SOURCE_NAME,
            time=time,
            recovered=Event.NOT_RECOVERED,
            extra=extra,
            tags=tags,
            original_alert=original_alert,
            original_message=message,
            related_interfaces=related_interfaces,
        )

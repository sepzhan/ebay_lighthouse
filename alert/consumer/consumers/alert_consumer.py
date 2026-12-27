import logging
import time
from typing import Any, Type

import redis
from django.conf import settings
from django.utils.module_loading import import_string
from django_redis import get_redis_connection

import common.const
from network.models import Device

from ...models import Event, TemporaryAlert
from ...utils.const import UNREAD_EVENT_KEY
from ...utils.structures import Alert, MessageFromDiffPlatform
from ..consumer_dispatchers.workflow_for_cert_renewal_dispatcher import (
    CertRenewalDispatcher,
)
from ..consumer_parsers import NetbrainParser, ZabbixParser
from ..consumer_parsers.parser import Parser
from .consumer import LighthouseConsumer

logger = logging.getLogger(__name__)


class AlertConsumer(LighthouseConsumer):
    message_parsers: dict[str, Type[ZabbixParser] | Type[NetbrainParser]] = {
        common.const.ZABBIX_SOURCE_NAME: ZabbixParser,
        common.const.NETBRAIN_SOURCE_NAME: NetbrainParser,
        common.const.LIGHTHOUSE_SOURCE_NAME: ZabbixParser,  # lighthouse parer use zabbix parser temporary
    }

    def __init__(self) -> None:
        super().__init__(
            queue_name=settings.ALERT_QUEUE_NAME,
            mq_config=settings.ALERT_CONSUMER_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )
        self.filter = AlertFilter()
        self.handler = AlertHandler()
        self.dispatcher = AlertDispatcher()
        self.workflow_dispatcher = WorkflowDispatcher()

    def get_parser(self, message: MessageFromDiffPlatform) -> Type[ZabbixParser] | Type[NetbrainParser] | None:
        from_ = message.get("from")
        assert from_ is not None
        parser = self.message_parsers.get(from_)
        if parser is not None:
            return parser
        logger.warning(f"unknown source: {from_}")
        return None

    def parse(self, message: MessageFromDiffPlatform) -> Alert | None:
        parser = self.get_parser(message)
        if parser is None:
            return None
        alert = parser().parse(message)
        logger.info(f"After parse, consumer alert from {message['from']}: {alert}")
        if alert is None:
            return None
        return alert

    @staticmethod
    def aggregate(alert: Alert) -> Event:
        event = Event.get_or_create_by_alert(alert)
        return event

    def post_handle(self, event: Event) -> None:
        if event.severity == Event.HARMLESS:
            return
        redis_client: redis.client.Redis = get_redis_connection()  # type: ignore
        redis_client.zadd(UNREAD_EVENT_KEY, {str(event.id): int(time.time())})
        redis_client.zremrangebyscore(UNREAD_EVENT_KEY, 0, int(time.time()) - 86400)

    @staticmethod
    def _should_verify(alert: Alert) -> bool:
        if alert["brief"] != settings.AP_DOWN_ALERT_TYPE:
            return False
        if alert["device"].type == Device.Aruba_WLC:
            return False

        return True

    def _on_message(self, message: MessageFromDiffPlatform) -> None:  # type: ignore[override]
        if (alert := self.parse(message)) is None:
            return
        if (alert := self.filter.filter(alert)) is None:
            return
        alert = self.handler.handle(alert)
        if self._should_verify(alert):
            TemporaryAlert.add_unverified_alert(alert)
            return
        self.handle_alert(alert)

    def handle_alert(self, alert: Alert) -> None:
        event = self.aggregate(alert)
        self.post_handle(event)

        received_events = Event.objects.filter(operation_status=Event.RECEIVED)
        logger.debug(f"{len(received_events)} event will be dispatch")
        for event in received_events:
            if self._should_workflow_dispatcher(event):
                self.workflow_dispatcher.dispatch(event)
            else:
                self.dispatcher.dispatch(event)

    def _should_workflow_dispatcher(self, event: Event) -> bool:
        if event.brief.split(":")[-1] == "Certificate about to expire":
            return True
        return False


class AlertFilter:
    def __init__(self) -> None:
        self.filters = [import_string(filter_item) for filter_item in settings.ALERT_FILTERS]

    def filter(self, alert: Alert) -> Alert | None:
        for filter_item in self.filters:
            try:
                if (alert := filter_item().filter(alert)) is None:
                    return None
            except Exception:
                import traceback

                logger.error(traceback.format_exc())
                raise
        return alert


class AlertDispatcher:
    def __init__(self) -> None:
        self.dispatchers = [import_string(dispatcher) for dispatcher in settings.EVENT_DISPATCHERS]

    def dispatch(self, event: Event, **kwargs: Any) -> None:
        for dispatcher in self.dispatchers:
            try:
                dispatcher(**kwargs).dispatch(event)
            except Exception:
                import traceback

                logger.error(traceback.format_exc())
                raise
        if event.operation_status == Event.RECEIVED:
            event.change_event_status(Event.UNACK)


class WorkflowDispatcher:
    def __init__(self) -> None:
        self.dispatcher_map = {
            "CertRenewalDispatcher": CertRenewalDispatcher,
        }

    def dispatch(self, event: Event, **kwargs: Any) -> None:
        try:
            if dispatcher := self._get_dispatcher_by_event(event):
                dispatcher(**kwargs).dispatch(event)
        except Exception:
            import traceback

            logger.error(traceback.format_exc())
            logger.error(f"event {event.id} failed to enter cert workflow due to format error, please check")
            event.change_event_status(Event.UNACK)
            raise

    def _get_dispatcher_by_event(self, event: Event) -> Type[CertRenewalDispatcher] | None:
        dispatcher_map_key = self._get_dispatcher_key(event)
        if dispatcher_map_key in list(key for key in self.dispatcher_map):
            logger.info(f"event {event.id} will be dispatch into {dispatcher_map_key}")
            return self.dispatcher_map[dispatcher_map_key]
        logger.error(f"{dispatcher_map_key} is not matched in workflow dispatchers")
        return None

    def _get_dispatcher_key(self, event: Event) -> str:
        if event.brief.split(":")[-1] == "Certificate about to expire":
            return "CertRenewalDispatcher"
        return ""


class AlertHandler:
    def __init__(self) -> None:
        self.handlers = [import_string(f) for f in settings.ALERT_HANDLERS]

    def handle(self, alert: Alert) -> Alert:
        for handler_class in self.handlers:
            original_alert = alert.copy()
            try:
                alert = handler_class().handle(alert)
            except Exception:
                import traceback

                logger.error(traceback.format_exc())
                alert = original_alert
                raise
        return alert

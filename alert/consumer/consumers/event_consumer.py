import logging

from django.conf import settings

import common.const
from alert.consumer.consumer_filters.flow_event_filter import FlowEventFilter
from alert.consumer.consumer_handlers.flow_event_handler import FlowEventHandler
from alert.consumer.consumer_parsers.flow_event_parser import FlowEventParser
from alert.consumer.consumers.consumer import LighthouseConsumer
from alert.utils.structures import EventResult
from utils.structure import DictStrAny

logger = logging.getLogger(__name__)


class EventConsumer(LighthouseConsumer):
    message_parsers = {common.const.SELF_HEALING_EVENT_SOURCE_NAME: FlowEventParser}
    message_handlers = {common.const.SELF_HEALING_EVENT_SOURCE_NAME: FlowEventHandler}
    message_filters = {common.const.SELF_HEALING_EVENT_SOURCE_NAME: FlowEventFilter}

    def __init__(self) -> None:
        super().__init__(
            queue_name=settings.FLOW_EVENT_RESULT_QUEUE,
            mq_config=settings.FLOW_EVENT_RESULT_MQ_CONFIG,
            consume_interval_seconds=settings.MQ_CONSUME_INTERVAL_SECONDS,
        )
        self.parser = None
        self.filter = None
        self.handler = None

    def _on_message(self, message: DictStrAny) -> None:
        self.set_parser_and_filter_and_handler(message)
        if not self.handler or not self.parser:
            return
        event_result: EventResult = self.parser.parse(message)
        if self.filter:
            if not (event_result := self.filter.filter(event_result)):
                return
        self.handler.handle(event_result)

    def set_parser_and_filter_and_handler(self, message: DictStrAny) -> None:
        from_ = message.get("from")
        assert from_ is not None
        parser_func = self.message_parsers.get(from_)
        handler_func = self.message_handlers.get(from_)
        filter_func = self.message_filters.get(from_)
        for attr_name, func in (("parser", parser_func), ("handler", handler_func), ("filter", filter_func)):
            if func is not None:
                setattr(self, attr_name, func)
            else:
                logger.warning(
                    f"Unknown source: {from_}, Event consumer can not " f"match {attr_name} from source: {from_}"
                )

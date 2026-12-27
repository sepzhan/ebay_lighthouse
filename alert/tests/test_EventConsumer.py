import json
from unittest.mock import patch

from django.test import TestCase

from ..consumer.consumer_filters.flow_event_filter import FlowEventFilter
from ..consumer.consumer_handlers.flow_event_handler import FlowEventHandler
from ..consumer.consumer_parsers.flow_event_parser import FlowEventParser
from ..consumer.consumers.event_consumer import EventConsumer
from ..utils.structures import EventResult


class EventConsumerTestCase(TestCase):
    event_result = EventResult(from_="flow", event_id=1, flow_result_status="no_result")

    @patch("alert.consumer.consumer_parsers.flow_event_parser.FlowEventParser.parse", return_value=event_result)
    @patch("alert.consumer.consumer_filters.flow_event_filter.FlowEventFilter.filter", return_value=event_result)
    @patch("alert.consumer.consumer_handlers.flow_event_handler.FlowEventHandler.handle")
    def test_on_alert(self, mock_handle, mock_filter, mock_parse):
        message = {
            "from": "self-healing",
        }
        event_consumer = EventConsumer()
        event_consumer.on_message(message)
        mock_parse.assert_called_once_with(message)
        mock_filter.assert_called_once_with(self.event_result)
        mock_handle.assert_called_once_with(self.event_result)

    def test_get_parser(self):
        message_from_flow = {"from": "self-healing"}
        evet_consumer = EventConsumer()
        evet_consumer.set_parser_and_filter_and_handler(message_from_flow)
        self.assertEqual(evet_consumer.parser, FlowEventParser)
        self.assertEqual(evet_consumer.filter, FlowEventFilter)
        self.assertEqual(evet_consumer.handler, FlowEventHandler)

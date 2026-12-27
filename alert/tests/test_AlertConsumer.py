from datetime import datetime
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase

from ..consumer.consumer_parsers import NetbrainParser, ZabbixParser
from ..consumer.consumers.alert_consumer import AlertConsumer
from ..models import Event
from ..utils.structures import Alert, Device


class AlertConsumerTestCase(TestCase):
    event = Event()

    @patch("alert.consumer.consumer_parsers.zabbix_parser.ZabbixParser.parse", return_value=Alert())  # type: ignore
    @patch(
        "alert.consumer.consumers.alert_consumer.AlertFilter.filter",
        return_value=Alert(),  # type: ignore
    )
    @patch(
        "alert.consumer.consumers.alert_consumer.AlertHandler.handle",
        return_value=Alert(brief="", device=Device("", "", "", "", "", "", "", "")),  # type: ignore
    )
    @patch("alert.consumer.consumers.alert_consumer.AlertConsumer.aggregate", return_value=event)
    @patch("alert.consumer.consumers.alert_consumer.AlertDispatcher.dispatch")
    def test_on_alert(self, mock_dispatch, mock_aggregate, mock_handle, mock_filter, mock_parse):
        message = {
            "from": "zabbix",
        }
        alert_time_str = "2020-01-01T00:00:00+00:00"
        alert_time = datetime.fromisoformat(alert_time_str)
        event = {
            "id": 1,
            "network_code": "x",
            "hostname": "host",
            "device_status": "prod",
            "console": "netsec_console",
            "alert_source": "zabbix",
            "brief": "1",
            "first_alert_time": alert_time,
            "last_alert_time": alert_time,
            "alerts": [1],
            "operation_history": [],
            "severity": Event.WARNING,
            "message": "...",
            "extra": "",
            "recovered": Event.NOT_RECOVERED,
            "operation_status": Event.RECEIVED,
        }
        event = Event.objects.create(**event)
        alert_consumer = AlertConsumer()
        alert_consumer.on_message(message)
        mock_parse.assert_called_once_with(message)
        mock_filter.assert_called_once_with(Alert())
        mock_filter.assert_called_once_with(Alert())
        mock_handle.assert_called_once_with(Alert())
        mock_aggregate.assert_called_once_with(Alert(brief="", device=Device("", "", "", "", "", "", "", "")))
        mock_dispatch.assert_called_once_with(event)

    def test_get_parser(self):
        message_from_zabbix = {"from": "zabbix"}
        message_from_netbrain = {"from": "netbrain"}
        alert_consumer = AlertConsumer()
        zabbix_parser = alert_consumer.get_parser(message_from_zabbix)
        self.assertEqual(zabbix_parser, ZabbixParser)
        netbrain_parser = alert_consumer.get_parser(message_from_netbrain)
        self.assertEqual(netbrain_parser, NetbrainParser)

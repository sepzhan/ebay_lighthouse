import copy
import json
import os
import re
from unittest.mock import patch

import responses
from django.conf import settings
from django.core.cache import BaseCache, caches
from django.test import TestCase
from pika.exceptions import AMQPChannelError, AMQPConnectionError

from alert.utils.api import fetch_device
from network.models import Device

from ..consumer.consumer_dispatchers.self_healing_flow_by_mq_dispatcher import (
    FlowMqDispatcher,
)
from ..consumer.consumer_parsers import ZabbixParser
from ..consumer.consumers.alert_consumer import AlertConsumer
from ..models import Event
from ..utils.const import PROD


class SelfHealingDispatcherTestCase(TestCase):
    cache: BaseCache

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        cls.test_data = json.loads(open(os.path.join(base_dir, "data_SelfHealingDispatcher.json")).read())
        cls.sso_resp = dict(
            method=responses.POST,
            url=re.compile(".*/as/token.oauth2"),
            body=json.dumps({"access_token": "XX", "token_type": "Bearer", "expires_in": 3599}),
        )
        cls.device_resp = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host1",
                            "dev_class": "x",
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.1",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.cache = caches[settings.PING_SSO_SETTINGS["token_cache"]]

    def setUp(self) -> None:
        self.cache.clear()
        fetch_device.cache_clear()  # type: ignore

    @responses.activate
    @patch("utils.snow.SNowHandler.create_incident_ticket_by_event", return_value="TIDXXX")
    @patch("utils.mq.MQClient.__new__", return_value=type("", (), {"publish": lambda x: None}))
    def test_dispatch_message_be_self_healing(self, mock_client, snow_mock):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        dispatcher = FlowMqDispatcher()
        message = copy.deepcopy(self.test_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def get_event_type_callback(request):
            self.assertEqual("/lighthouse_flow/api/v1/flow/flow-template/event_type/?in_use=True", request.path_url)
            return (200, {"Content-Type": "application/json"}, json.dumps(["a:1"]))

        responses.add_callback(
            responses.GET,
            re.compile(".*/lighthouse_flow/api/v1/flow/flow-template/event_type/"),
            callback=get_event_type_callback,
        )
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.SELF_HEALING, event.operation_status)
        self.assertEqual("TIDXXX", event.incident_ticket_t_id)

    @responses.activate
    @patch("utils.snow.SNowHandler.create_incident_and_assign_ticket", return_value="ICNXXX")
    @patch("utils.mq.MQClient.__new__", return_value=type("", (), {"publish": lambda x: None}))
    def test_dispatch_message_be_self_healing_not_matched(self, mock_client, snow_mock):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        dispatcher = FlowMqDispatcher()
        message = copy.deepcopy(self.test_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def get_event_type_callback(request):
            self.assertEqual("/lighthouse_flow/api/v1/flow/flow-run/event_type/?in_use=True", request.path_url)
            return (200, {"Content-Type": "application/json"}, json.dumps([]))

        responses.add_callback(
            responses.GET,
            re.compile(".*/lighthouse_flow/api/v1/flow/flow-run/event_type/"),
            callback=get_event_type_callback,
        )
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.UNACK, event.operation_status)

    @responses.activate
    @patch("utils.snow.SNowHandler.create_incident_ticket_by_event", side_effect=ConnectionError())
    @patch("utils.mq.MQClient.__new__", return_value=type("", (), {"publish": lambda x: None}))
    def test_dispatch_message_be_self_healing_create_ticket_error1(self, mock_client, snow_mock):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        dispatcher = FlowMqDispatcher()
        message = copy.deepcopy(self.test_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def get_event_type_callback(request):
            self.assertEqual("/lighthouse_flow/api/v1/flow/flow-template/event_type/?in_use=True", request.path_url)
            return (200, {"Content-Type": "application/json"}, json.dumps(["a:1"]))

        responses.add_callback(
            responses.GET,
            re.compile(".*/lighthouse_flow/api/v1/flow/flow-template/event_type/"),
            callback=get_event_type_callback,
        )
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.UNACK, event.operation_status)

    @responses.activate
    @patch("utils.snow.SNowHandler.create_incident_ticket_by_event", return_value="ICNXXX")
    @patch(
        "utils.mq.MQClient.__new__",
        return_value=type(
            "", (), {"publish": lambda: (_ for _ in ()).throw(AMQPConnectionError()), "close": lambda: None}
        ),
    )
    def test_dispatch_message_be_self_healing_create_ticket_error2(self, mock_client, snow_mock):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        dispatcher = FlowMqDispatcher()
        message = copy.deepcopy(self.test_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def get_event_type_callback(request):
            self.assertEqual("/lighthouse_flow/api/v1/flow/flow-template/event_type/?in_use=True", request.path_url)
            return (200, {"Content-Type": "application/json"}, json.dumps(["a:1"]))

        responses.add_callback(
            responses.GET,
            re.compile(".*/lighthouse_flow/api/v1/flow/flow-template/event_type/"),
            callback=get_event_type_callback,
        )
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.UNACK, event.operation_status)

    @responses.activate
    @patch("utils.snow.SNowHandler.create_incident_ticket_by_event", return_value="ICNXXX")
    @patch(
        "utils.mq.MQClient.__new__",
        return_value=type(
            "", (), {"publish": lambda: (_ for _ in ()).throw(AMQPChannelError()), "close": lambda: None}
        ),
    )
    def test_dispatch_message_be_self_healing_create_ticket_error3(self, mock_client, snow_mock):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        dispatcher = FlowMqDispatcher()
        message = copy.deepcopy(self.test_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def get_event_type_callback(request):
            self.assertEqual("/lighthouse_flow/api/v1/flow/flow-template/event_type/?in_use=True", request.path_url)
            return (200, {"Content-Type": "application/json"}, json.dumps(["a:1"]))

        responses.add_callback(
            responses.GET,
            re.compile(".*/lighthouse_flow/api/v1/flow/flow-template/event_type/"),
            callback=get_event_type_callback,
        )
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.UNACK, event.operation_status)

    @responses.activate
    def test_dispatch_SP_device_do_not_dispatch(self):
        responses.add(**self.sso_resp)
        device_resp = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host1",
                            "dev_class": Device.SP_Managed_Router,
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.1",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        responses.add(**device_resp)
        dispatcher = FlowMqDispatcher()
        message = copy.deepcopy(self.test_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def get_event_type_callback(request):
            self.assertEqual("/lighthouse_flow/api/v1/flow/flow-template/event_type/?in_use=True", request.path_url)
            return (200, {"Content-Type": "application/json"}, json.dumps(["a:1"]))

        responses.add_callback(
            responses.GET,
            re.compile(".*/lighthouse_flow/api/v1/flow/flow-template/event_type/"),
            callback=get_event_type_callback,
        )
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.RECEIVED, event.operation_status)

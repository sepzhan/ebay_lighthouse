import copy
import json
import os
import re
from unittest.mock import patch

import responses
from django.test import TestCase
from pika.exceptions import AMQPChannelError, AMQPConnectionError

from ..consumer.consumer_dispatchers.workflow_for_cert_renewal_dispatcher import (
    CertRenewalDispatcher,
)
from ..consumer.consumer_parsers import ZabbixParser
from ..consumer.consumers.alert_consumer import AlertConsumer
from ..models import Event
from ..utils.api import fetch_device
from ..utils.const import PROD


class CertRenewalDispatchTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        test_data = json.loads(open(os.path.join(base_dir, "data_CertRenewalDispatcher.json")).read())
        cls.netsec_data = test_data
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
        fetch_device.cache_clear()

    @responses.activate
    @patch("utils.mq.MQClient.__new__", return_value=type("", (), {"publish": lambda x: None}))
    def test_dispatch_cert_renewal_to_workflow(self, mock_client):
        # Mock the publish method to store the data in a variable.
        data_published: dict[str, str] | None = None

        # Set the publish method to capture the data published.
        def mock_publish(payload):
            nonlocal data_published
            data_published = json.loads(payload)

        # Replace the publish method with the mock_publish.
        mock_client.return_value.publish = mock_publish

        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = CertRenewalDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(event.hostname, data_published["hostname"])
        self.assertEqual(dispatcher.event_type, data_published["event_type"])
        self.assertEqual(dispatcher._get_cert_name(event), data_published["cert_name"])
        self.assertEqual(dispatcher._get_partition(event), data_published["partition"])
        self.assertEqual(dispatcher._get_expire_datetime(event), data_published["expire_time"])
        self.assertEqual(Event.UNACK, event.operation_status)

    @responses.activate
    @patch(
        "utils.mq.MQClient.__new__",
        return_value=type(
            "", (), {"publish": lambda: (_ for _ in ()).throw(AMQPConnectionError()), "close": lambda: None}
        ),
    )
    def test_dispatch_cert_renewal_to_workflow_AMQPConnectionError(self, mock_client):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = CertRenewalDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.RECEIVED, event.operation_status)

    @responses.activate
    @patch(
        "utils.mq.MQClient.__new__",
        return_value=type(
            "", (), {"publish": lambda: (_ for _ in ()).throw(AMQPChannelError()), "close": lambda: None}
        ),
    )
    def test_dispatch_cert_renewal_to_workflow_AMQPChannelError(self, mock_client):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = CertRenewalDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)
        dispatcher.dispatch(event)
        event.refresh_from_db()
        self.assertEqual(Event.RECEIVED, event.operation_status)

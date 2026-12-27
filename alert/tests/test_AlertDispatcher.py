import copy
import json
import os
import re
from unittest.mock import patch

import responses
from django.conf import settings
from django.test import TestCase

from ..consumer.consumer_dispatchers.slack_alert_dispatcher import (
    SlackDispatcher as SlackAlertDispatcher,
)
from ..consumer.consumer_parsers import ZabbixParser
from ..consumer.consumers.alert_consumer import AlertConsumer
from ..utils.api import fetch_device
from ..utils.const import PROD


class SlackAlertConsumerTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        test_data = json.loads(open(os.path.join(base_dir, "data_SlackAlertDispatcher.json")).read())
        cls.netsec_data = test_data[0]
        cls.other_data = test_data[1]
        cls.devops_data = test_data[2]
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
        # Device.objects.create(dev_class=Device.Palo_Alto_Firewall,
        #                       name='host1', mgmt_ip='1.1.1.1')
        # Device.objects.create(
        #     dev_class=Device.Aruba_WLC, name='host2', mgmt_ip='2.2.2.2')
        # Device.objects.create(dev_class=Device.Unclassified_Device,
        #                       name='host3', mgmt_ip='3.3.3.3')
        # cls.netsec_tag = EventTag.objects.create(name='netsec_console')
        # cls.devops_tag = EventTag.objects.create(name='devops_console')
        # cls.netops_tag = EventTag.objects.create(name='netops')

    @responses.activate
    def test_dispatch_message_to_slack(self):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = SlackAlertDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def request_dispatch_alert(request):
            body_json = json.loads(request.body)
            is_channel_validate = body_json["channel"] == "G013ES3E9EK"
            is_text_validate = body_json["text"] == "Summary: host1 -- test:netsec\nDescription: this is a test"
            is_header_validate = (
                request.headers["content-type"] == "application/json"
                and request.headers["authorization"] == f"Bearer {settings.GNS_API_SETTINGS['slack']['token']}"
            )
            if not all([is_channel_validate, is_text_validate, is_header_validate]):
                return 500, {}, ""
            else:
                resp_body = {
                    "ok": True,
                    "channel": "G013ES3E9EK",
                    "ts": "1592531303.000100",
                    "message": {
                        "bot_id": "B013VQNSFBM",
                        "type": "message",
                        "text": "Summary: host1 -- test:netsec\nDescription: this is a test",
                        "user": "W014KDQSXRN",
                        "ts": "1592531303.000100",
                        "team": "T1Y4X349L",
                        "bot_profile": {
                            "id": "B013VQNSFBM",
                            "deleted": False,
                            "name": "gnsbot",
                            "updated": 1589842374,
                            "app_id": "A013SKWMZ2Q",
                            "icons": {
                                "i_36": "https://s.c/36.png",
                                "i_48": "https://s.c/48.png",
                                "i_72": "https://s.c/72.png",
                            },
                            "team_id": "T1Y4X349L",
                        },
                        "blocks": [],
                    },
                    "response_metadata": {},
                }
                return 201, {}, json.dumps(resp_body)

        responses.add_callback(responses.POST, re.compile(".*/api/chat.postMessage"), callback=request_dispatch_alert)
        result = dispatcher.dispatch(event)
        self.assertTrue(result["ok"])
        self.assertEqual(result["sent"], 1)
        self.assertTrue(result["netsec_console"])

    @responses.activate
    def test_slack_message_rejected(self):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = SlackAlertDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        responses.add(
            responses.POST,
            re.compile(".*/api/chat.postMessage"),
            body=json.dumps({"ok": False, "error": "channel_not_found"}),
            content_type="application/json",
        )
        result = dispatcher.dispatch(event)
        self.assertFalse(result["ok"])
        self.assertEqual(result["sent"], 0)
        self.assertFalse(result["netsec_console"])

    @responses.activate
    def test_slack_message_conn_exception(self):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = SlackAlertDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)
        with patch("requests.post") as mock:
            mock.side_effect = ConnectionError()
            result = dispatcher.dispatch(event)
        self.assertFalse(result["ok"])
        self.assertEqual(result["sent"], 0)
        self.assertFalse(result["netsec_console"])

    @responses.activate
    def test_slack_message_http_exception(self):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = SlackAlertDispatcher()
        message = copy.deepcopy(self.netsec_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        responses.add(
            responses.POST,
            re.compile(".*/api/chat.postMessage"),
            body=json.dumps({"ok": False, "error": "not_found"}),
            content_type="application/json",
            status=404,
        )
        result = dispatcher.dispatch(event)
        self.assertFalse(result["ok"])
        self.assertEqual(result["sent"], 0)
        self.assertFalse(result["netsec_console"])

    @responses.activate
    def test_slack_message_no_channel(self):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = SlackAlertDispatcher()
        message = copy.deepcopy(self.other_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)
        with patch("requests.post") as mock:  # if test fails (request is
            mock.side_effect = ConnectionError()  # sent), respond with error
            result = dispatcher.dispatch(event)
        self.assertTrue(result["ok"])
        self.assertEqual(result["sent"], 0)
        self.assertIsNone(result.get("netsec_console"))
        self.assertIsNone(result.get("netops"))

    @responses.activate
    def test_slack_message_multi_channel(self):
        responses.add(**self.device_resp)
        responses.add(**self.sso_resp)
        dispatcher = SlackAlertDispatcher()
        message = copy.deepcopy(self.devops_data)
        alert = self.alert_parser.parse(message)
        event = AlertConsumer().aggregate(alert)

        def request_dispatch_alert(request):
            body_json = json.loads(request.body)
            is_channel_validate = body_json["channel"] == "G013ES3E9EK"
            is_text_validate = body_json["text"] == "Summary: host1 -- test:devops\nDescription: this is a test"
            is_header_validate = (
                request.headers["content-type"] == "application/json"
                and request.headers["authorization"] == f"Bearer {settings.GNS_API_SETTINGS['slack']['token']}"
            )
            if not all([is_channel_validate, is_text_validate, is_header_validate]):
                return 500, {}, ""
            else:
                resp_body = {
                    "ok": True,
                    "channel": "G013ES3E9EK",
                    "ts": "1592531303.000100",
                    "message": {
                        "bot_id": "B013VQNSFBM",
                        "type": "message",
                        "text": "Summary: host3 -- test:devops\nDescription: this is a test",
                        "user": "W014KDQSXRN",
                        "ts": "1592531303.000100",
                        "team": "T1Y4X349L",
                        "bot_profile": {
                            "id": "B013VQNSFBM",
                            "deleted": False,
                            "name": "gnsbot",
                            "updated": 1589842374,
                            "app_id": "A013SKWMZ2Q",
                            "icons": {
                                "i_36": "https://s.c/36.png",
                                "i_48": "https://s.c/48.png",
                                "i_72": "https://s.c/72.png",
                            },
                            "team_id": "T1Y4X349L",
                        },
                        "blocks": [],
                    },
                    "response_metadata": {},
                }
                return 201, {}, json.dumps(resp_body)

        responses.add_callback(responses.POST, re.compile(".*/api/chat.postMessage"), callback=request_dispatch_alert)
        result = dispatcher.dispatch(event)
        self.assertTrue(result["ok"])
        self.assertEqual(result["sent"], 2)
        self.assertTrue(result["netsec_console"])
        self.assertTrue(result["devops_console"])

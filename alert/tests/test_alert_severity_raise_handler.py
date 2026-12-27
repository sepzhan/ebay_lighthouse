import json
import os
import re

import responses
from django.core.cache import cache
from django.test import TestCase
from responses import matchers

from ..consumer.consumer_handlers.alert_severity_raise_handler import (
    AlertSeverityRaiseHandler,
)
from ..consumer.consumer_parsers import ZabbixParser
from ..models import Event
from ..utils.api import fetch_device
from ..utils.const import PROD


class AlertSeverityRaiseHandlerTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        with open(os.path.join(base_dir, "data_AlertSeverityRaiseHandler.json"), "r") as f:
            cls.test_data_set: dict = json.load(f)
        cls.sso_resp = dict(
            method=responses.POST,
            url=re.compile(".*/as/token.oauth2"),
            body=json.dumps({"access_token": "XX", "token_type": "Bearer", "expires_in": 3599}),
        )
        cls.device_resp1 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            match=[matchers.query_param_matcher({"name": "host3", "pageSize": "1000"})],
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host3",
                            "dev_class": "Aruba WLC",
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.3",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.device_resp2 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            match=[matchers.query_param_matcher({"name": "host4", "pageSize": "1000"})],
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 2,
                            "location__network_code": "x",
                            "name": "host4",
                            "dev_class": "x",
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.4",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.device_resp3 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            match=[
                matchers.query_param_matcher(
                    {"name": "host3", "pageSize": "1000", "status__in": "prod", "dev_class__in": "Aruba WLC"}
                )
            ],
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host3",
                            "dev_class": "Aruba WLC",
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.3",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.device_resp4 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            match=[
                matchers.query_param_matcher(
                    {"name": "host4", "pageSize": "1000", "status__in": "prod", "dev_class__in": "Aruba WLC"}
                )
            ],
            body=json.dumps({"results": []}),
            content_type="application/json",
        )

    def setUp(self) -> None:
        cache.clear()

        fetch_device.cache_clear()  # type: ignore

    @responses.activate
    def test_handle_wlc_ap_down_alert(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp1)
        responses.add(**self.device_resp2)
        responses.add(**self.device_resp3)
        responses.add(**self.device_resp4)
        message1 = self.test_data_set["ap_down_alert1"]
        message2 = self.test_data_set["ap_down_alert2"]
        alert1 = self.alert_parser.parse(message1)
        alert2 = self.alert_parser.parse(message2)
        handler = AlertSeverityRaiseHandler()
        handled_alert1 = handler.handle(alert1)
        handled_alert2 = handler.handle(alert2)
        self.assertEqual(handled_alert1["severity"], Event.CRITICAL)
        self.assertEqual(handled_alert2["severity"], "Minor")

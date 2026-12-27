import json
import os
import re
from unittest.mock import patch

import responses
from django.test import TestCase

from common.const import NETBRAIN_SOURCE_NAME, ZABBIX_SOURCE_NAME

from ..consumer.consumer_parsers import NetbrainParser, ZabbixParser
from ..models import Event
from ..utils.const import PROD


class ZabbixParserTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_ZabbixParser.json")).read())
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
                            "name": "aaa",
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

    def test_device_not_exists(self):
        parser = ZabbixParser()
        with patch("alert.consumer.consumer_parsers." "zabbix_parser.fetch_device") as mock:
            mock.return_value = None
            for message in self.test_data_set["device_not_exists"]:
                self.assertIsNone(parser.parse(message))

    @responses.activate
    def test_the_alert_source(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = ZabbixParser()
        message = self.test_data_set["not_recovered"]
        alert = parser.parse(message)
        self.assertEqual(ZABBIX_SOURCE_NAME, alert["alert_source"])

    @responses.activate
    def test_netsec_tag(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = ZabbixParser()
        message = self.test_data_set["netsec_tag"]
        alert = parser.parse(message)
        self.assertIn("netsec_console", [tag.name for tag in alert["tags"]])

    @responses.activate
    def test_gpvpn_tag(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = ZabbixParser()
        message = self.test_data_set["gpvpn_tag"]
        alert = parser.parse(message)
        self.assertIn("vpn_console", [tag.name for tag in alert["tags"]])

    @responses.activate
    def test_netops_console(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = ZabbixParser()
        message = self.test_data_set["netops_tag"]
        alert = parser.parse(message)
        self.assertEqual(Event.NETOPS, alert["console"])

    @responses.activate
    def test_recovered(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = ZabbixParser()
        message = self.test_data_set["recovered"]
        alert = parser.parse(message)
        self.assertEqual(alert["recovered"], "yes")

    @responses.activate
    def test_not_recovered(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = ZabbixParser()
        message = self.test_data_set["not_recovered"]
        alert = parser.parse(message)
        self.assertEqual(alert["recovered"], "no")

    def test_parse_host(self):
        message = {
            "tags": {
                "class": "HW Status",
                "detail": "AP Down",
                "device_name": "hpn1-2-wm01",
            },
            "host": "hostname",
            "text": "xxx",
        }
        host = ZabbixParser().parse_host(message)
        self.assertEqual("hpn1-2-wm01", host)


class NetBrainParserTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_NetBrainParser.json")).read())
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
                            "name": "aaa",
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

    def test_device_not_exists(self):
        parser = NetbrainParser()
        with patch("alert.consumer.consumer_parsers." "netbrain_parser.fetch_device") as mock:
            mock.return_value = None
            for message in self.test_data_set["device_not_exists"]:
                self.assertIsNone(parser.parse(message))

    @responses.activate
    def test_the_alert_source(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = NetbrainParser()
        message = self.test_data_set["not_recovered"]
        alert = parser.parse(message)
        self.assertEqual(NETBRAIN_SOURCE_NAME, alert["alert_source"])

    @responses.activate
    def test_netsec_console(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = NetbrainParser()
        message = self.test_data_set["netsec_tag"]
        alert = parser.parse(message)
        self.assertEqual(Event.NETSEC, alert["console"])

    @responses.activate
    def test_netops_console(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = NetbrainParser()
        message = self.test_data_set["netops_tag"]
        alert = parser.parse(message)
        self.assertIn(Event.NETOPS, alert["console"])

    @responses.activate
    def test_not_recovered(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        parser = NetbrainParser()
        message = self.test_data_set["not_recovered"]
        alert = parser.parse(message)
        self.assertEqual(alert["recovered"], "no")

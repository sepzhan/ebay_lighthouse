import json
import os
import re
from unittest.mock import MagicMock, patch

import mongomock
import responses
from django.core.cache import BaseCache, cache
from django.test import TestCase

from alert.consumer.consumer_filters.lb_cert_alert_filter import LBCertFilter
from alert.consumer.consumer_filters.operation_down_interface_filter import (
    OperationDownInterfaceFilter,
)
from alert.consumer.consumer_filters.pre_device_filter import PreProdFilter
from alert.consumer.consumer_parsers import ZabbixParser
from net_tools.models import ExtraInterfaceMap, InterfaceBase
from network.models import Device

from ..consumer.consumer_filters.ap_down_filter import ApDownAlertFilter
from ..utils.api import fetch_device
from ..utils.const import PRE_PROD, PROD
from ..utils.structures import Alert

HOST = "127.0.0.1"


class AlertFilterTestCase(TestCase):
    cache: BaseCache

    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_AlertFilter.json")).read())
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
                            "status": PRE_PROD,
                            "mgmt_ip": "1.1.1.1",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )

    def setUp(self) -> None:
        cache.clear()
        fetch_device.cache_clear()  # type: ignore

    @responses.activate
    def test_filter_pred_prod(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        message = self.test_data_set["filter_pre_prod"]
        alert = self.alert_parser.parse(message)
        filter = PreProdFilter()
        filtered_alert = filter.filter(alert)
        self.assertEqual(filtered_alert, None)

    @responses.activate
    def test_filter_prod(self):
        device_resp = self.device_resp.copy()
        device_resp["body"] = json.dumps(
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
        )
        responses.add(**self.sso_resp)
        responses.add(**device_resp)
        message = self.test_data_set["filter_prod"]
        alert = self.alert_parser.parse(message)
        filter = PreProdFilter()
        filtered_alert = filter.filter(alert)
        self.assertNotEqual(filtered_alert, None)

    @responses.activate
    @mongomock.patch(servers=((HOST, 27017),))
    def test_filter_admin_up(self):
        InterfaceBase.objects.create(
            device_name="aaa", name="Ethernet1/27/3", mac_addr="70:61:7B:3A:69:89", op_status=True
        )
        ExtraInterfaceMap.objects.create(extra_format="Ethernet", interface_format="Ethernet")
        device_resp = self.device_resp.copy()
        device_resp["body"] = json.dumps(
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
        )
        responses.add(**self.sso_resp)
        responses.add(**device_resp)
        message = self.test_data_set["filter_admin_status"]
        alert = self.alert_parser.parse(message)
        filter = OperationDownInterfaceFilter()
        filtered_alert = filter.filter(alert)
        self.assertNotEqual(filtered_alert, None)

    @responses.activate
    @mongomock.patch(servers=((HOST, 27017),))
    def test_filter_admin_down(self):
        InterfaceBase.objects.create(
            device_name="aaa", name="Ethernet1/27/3", mac_addr="70:61:7B:3A:69:89", op_status=False
        )
        ExtraInterfaceMap.objects.create(extra_format="Ethernet", interface_format="Ethernet")
        device_resp = self.device_resp.copy()
        device_resp["body"] = json.dumps(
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
        )
        responses.add(**self.sso_resp)
        responses.add(**device_resp)
        message = self.test_data_set["filter_admin_status"]
        alert = self.alert_parser.parse(message)
        filter = OperationDownInterfaceFilter()
        filtered_alert = filter.filter(alert)
        self.assertEqual(filtered_alert, None)

    @responses.activate
    def test_filter_LB_cert_alert0(self):
        filter = LBCertFilter()
        device_resp1 = self.device_resp.copy()
        device_resp1["body"] = json.dumps(
            {
                "results": [
                    {
                        "id": 1,
                        "location__network_code": "x",
                        "name": "dbx-entlb-001",
                        "dev_class": "x",
                        "device_model__pid": "x",
                        "status": PROD,
                        "mgmt_ip": "1.1.1.1",
                        "controller_name": "",
                    }
                ]
            }
        )
        responses.add(**self.sso_resp)
        responses.add(**device_resp1)
        message0 = self.test_data_set["filter_LB_cert_alert"][0]
        alert0 = self.alert_parser.parse(message0)
        filtered_alert0 = filter.filter(alert0)
        self.assertNotEqual(filtered_alert0, None)

    @responses.activate
    def test_filter_LB_cert_alert(self):
        filter = LBCertFilter()
        device_resp1 = self.device_resp.copy()
        device_resp1["body"] = json.dumps(
            {
                "results": [
                    {
                        "id": 1,
                        "location__network_code": "x",
                        "name": "dbx-entlb-002",
                        "dev_class": "x",
                        "device_model__pid": "x",
                        "status": PROD,
                        "mgmt_ip": "1.1.1.1",
                        "controller_name": "",
                    }
                ]
            }
        )
        responses.add(**self.sso_resp)
        responses.add(**device_resp1)
        message1 = self.test_data_set["filter_LB_cert_alert"][1]
        message2 = self.test_data_set["filter_LB_cert_alert"][2]
        alert1 = self.alert_parser.parse(message1)
        alert2 = self.alert_parser.parse(message2)
        filtered_alert1 = filter.filter(alert1)
        filtered_alert2 = filter.filter(alert2)
        self.assertEqual(filtered_alert1, None)
        self.assertNotEqual(filtered_alert2, None)

    @patch("alert.consumer.consumer_filters.ap_down_filter.Device.objects.filter")
    def test_filter(self, mock_filter):
        alert = Alert(device=MagicMock(hostname="test_hostname"), brief="HW Status:AP Down")
        filter_obj = ApDownAlertFilter()

        alert["brief"] = "Other Status"
        self.assertEqual(filter_obj.filter(alert), alert)

        alert["brief"] = "HW Status:AP Down"
        mock_filter.return_value.first.return_value = MagicMock(status=Device.MAINTAIN)
        self.assertIsNone(filter_obj.filter(alert))

        mock_filter.return_value.first.return_value = None
        self.assertEqual(filter_obj.filter(alert), alert)

        mock_filter.return_value.first.return_value = MagicMock(status="Other Status")
        self.assertEqual(filter_obj.filter(alert), alert)

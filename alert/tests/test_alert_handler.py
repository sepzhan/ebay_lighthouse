import json
import os
import re
from datetime import datetime
from unittest.mock import patch

import mongomock
import pymongo
import responses
from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from freezegun import freeze_time

from lighthouse.settings import BGP_PEER_STATE_NOT_ESTABLISHED
from net_tools.models import ExtraInterfaceMap, InterfaceBase
from network.models import Device

from ..consumer.consumer_handlers.alert_association_handler import (
    AlertAssociationHandler,
)
from ..consumer.consumer_handlers.alert_mute_handler import AlertMuteHandler
from ..consumer.consumer_parsers import ZabbixParser
from ..models import AlertMuteRule, Event
from ..utils.api import fetch_device
from ..utils.const import MAINTAIN, PROD
from ..utils.structures import Device as DeviceObj


class AlertMuteHandlerTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        with open(os.path.join(base_dir, "data_AlertMuteHandler.json"), "r") as f:
            cls.test_data_set: dict = json.load(f)
        cls.sso_resp = dict(
            method=responses.POST,
            url=re.compile(".*/as/token.oauth2"),
            body=json.dumps({"access_token": "XX", "token_type": "Bearer", "expires_in": 3599}),
        )
        cls.device_prod_resp = dict(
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
        cls.device_maintain_resp = dict(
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
                            "status": MAINTAIN,
                            "mgmt_ip": "1.1.1.1",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.device_mute_resp = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host5",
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
        cls.bgp_peer_alert_resp_0 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host5",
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
        cls.bgp_peer_alert_resp_1 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host5-peer",
                            "dev_class": "x",
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.2",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.mute_bgp_alert_1 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host6",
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
        cls.mute_bgp_alert_2 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host7",
                            "dev_class": "x",
                            "device_model__pid": "x",
                            "status": MAINTAIN,
                            "mgmt_ip": "1.1.1.4",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )
        cls.interface_alert_resp0 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host7",
                            "dev_class": "x",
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
        cls.interface_alert_resp1 = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "host8",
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
        rule = cls.test_data_set["alter_mute_rule"]
        cls.rule = AlertMuteRule.objects.create(**rule)

    def setUp(self) -> None:
        cache.clear()
        fetch_device.cache_clear()  # type: ignore

    @responses.activate
    def test_filter_prod(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_prod_resp)
        message = self.test_data_set["filter_prod"]
        alert = self.alert_parser.parse(message)
        handler = AlertMuteHandler()
        handled_alert = handler.handle(alert)
        self.assertEqual(handled_alert, alert)

    @responses.activate
    def test_filter_non_prod(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_maintain_resp)
        message = self.test_data_set["filter_non_prod"]
        alert = self.alert_parser.parse(message)
        handler = AlertMuteHandler()
        handled_alert = handler.handle(alert)
        self.assertEqual(handled_alert["severity"], Event.HARMLESS)

    @responses.activate
    def test_filter_alert_device_is_not_maintain(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_prod_resp)
        message = self.test_data_set["device_is_not_maintain"]
        alert = self.alert_parser.parse(message)
        handler = AlertMuteHandler()
        freeze_datetime = datetime(2020, 7, 10, 1)
        with freeze_time(freeze_datetime):
            handled_alert = handler.handle(alert)
        self.assertEqual(handled_alert, alert)

    @responses.activate
    def test_filter_alert_device_is_maintain(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_maintain_resp)
        message = self.test_data_set["device_is_maintain"]
        alert = self.alert_parser.parse(message)
        handler = AlertMuteHandler()
        freeze_datetime = datetime(2020, 7, 10, 1)
        with freeze_time(freeze_datetime):
            handled_alert = handler.handle(alert)
        self.assertEqual(handled_alert["severity"], Event.HARMLESS)

    @responses.activate
    def test_filter_block_by_rules(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_mute_resp)
        message = self.test_data_set["block_alert"]
        alert = self.alert_parser.parse(message)
        alert_copy = alert.copy()
        handler = AlertMuteHandler()
        freeze_datetime = datetime(2020, 7, 17)
        with freeze_time(freeze_datetime):
            handled_alert = handler.handle(alert)
        self.assertEqual(handled_alert["severity"], Event.HARMLESS)
        self.rule.is_active = False
        self.rule.save(update_fields=["is_active"])
        with freeze_time(freeze_datetime):
            handled_alert = handler.handle(alert_copy)
        self.assertEqual(handled_alert["severity"].lower(), Event.MINOR)

    @responses.activate
    def test_filter_block_by_expired_rules(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_prod_resp)
        message = self.test_data_set["unblock_alert"]
        alert = self.alert_parser.parse(message)
        handler = AlertMuteHandler()
        freeze_datetime = datetime(2020, 7, 19)
        with freeze_time(freeze_datetime):
            handled_alert = handler.handle(alert)
        self.assertEqual(handled_alert["severity"].lower(), Event.CRITICAL)

    @responses.activate
    def test_handle_bgp_peer_alert(self):
        Event.objects.create(
            hostname="host5-peer",
            device_status="prod",
            console=Event.NETOPS,
            alert_source="zabbix",
            brief=BGP_PEER_STATE_NOT_ESTABLISHED,
            first_alert_time="2020-07-18T07:00:00.000+00:00",
            last_alert_time="2020-07-18T09:00:00.000+00:00",
            severity=Event.WARNING,
            message="test",
            extra="1.1.1.1",
        )
        responses.add(**self.sso_resp)
        responses.add(**self.bgp_peer_alert_resp_0)
        responses.add(**self.bgp_peer_alert_resp_1)
        message = self.test_data_set["bgp_peer_alert1"]
        alert = self.alert_parser.parse(message)
        alert_copy = alert.copy()
        handler = AlertAssociationHandler()
        handled_alert = handler.handle(alert)
        self.assertEqual("host5-peer", handled_alert["device"].hostname)
        self.assertEqual(alert_copy["brief"], handled_alert["brief"])
        self.assertEqual("1.1.1.1", handled_alert["extra"])
        self.assertEqual(alert_copy["severity"], handled_alert["severity"])
        self.assertEqual(alert_copy["time"], handled_alert["time"])
        self.assertEqual(alert_copy["console"], handled_alert["console"])
        self.assertEqual(alert_copy["alert_source"], handled_alert["alert_source"])
        self.assertEqual(alert_copy["message"], handled_alert["message"])

    @responses.activate
    def test_handle_mute_bgp_alert(self):
        InterfaceBase.objects.create(
            device_name="host6",
            name="TenGigabitEthernet2",
            mac_addr="70:61:7B:3A:69:88",
            cr_end_datetime="2022-01-31 18:00:00.000000",
            cr_number="cN001",
            ip_addr="1.1.1.2",
            is_maintain=1,
        )
        InterfaceBase.objects.create(
            device_name="host7",
            name="TenGigabitEthernet3",
            mac_addr="70:61:7B:3A:69:89",
            is_maintain=0,
            ip_addr="1.1.1.3",
        )
        Device.objects.create(name="host7", dev_class="x", status=MAINTAIN, mgmt_ip="1.1.1.4")
        responses.add(**self.sso_resp)
        responses.add(**self.mute_bgp_alert_1)
        responses.add(**self.mute_bgp_alert_2)
        message1 = self.test_data_set["bgp_peer_alert1"]
        message2 = self.test_data_set["bgp_peer_alert2"]
        message3 = self.test_data_set["ospf_alert1"]
        alert1 = self.alert_parser.parse(message1)
        alert2 = self.alert_parser.parse(message2)
        alert3 = self.alert_parser.parse(message3)
        handler = AlertAssociationHandler()
        handled_alert1 = handler.handle(alert1)
        handled_alert2 = handler.handle(alert2)
        handled_alert3 = handler.handle(alert3)
        self.assertEqual("1.1.1.2", handled_alert1["extra"])
        self.assertEqual(Event.MINOR, handled_alert1["severity"])
        self.assertEqual("1.1.1.3", handled_alert2["extra"])
        self.assertEqual(Event.MINOR, handled_alert2["severity"])
        self.assertEqual("1.1.1.2", handled_alert3["extra"])
        self.assertEqual(Event.MINOR, handled_alert3["severity"])
        interface_name1 = "host6:TenGigabitEthernet2"
        interface_name2 = "host7:TenGigabitEthernet3"
        interface_name3 = "host6:TenGigabitEthernet2"
        self.assertEqual(handled_alert1["related_interfaces"], interface_name1)
        self.assertEqual(handled_alert2["related_interfaces"], interface_name2)
        self.assertEqual(handled_alert3["related_interfaces"], interface_name3)

    @responses.activate
    @patch("net_tools.utils.parse_tools.logger")
    @mongomock.patch(servers=(("127.0.0.1", 27017),))
    def test_handle_interface_mute_alert(self, mock_logger):
        InterfaceBase.objects.create(
            device_name="host7",
            name="TenGigabitEthernet1",
            mac_addr="70:61:7B:3A:69:88",
            cr_end_datetime="2022-01-31 18:00:00.000000",
            cr_number="cN001",
            is_maintain=1,
        )
        ExtraInterfaceMap.objects.create(extra_format="TenGigE", interface_format="TenGigabitEthernet")
        ExtraInterfaceMap.objects.create(extra_format="TenGigE", interface_format="TenGigE")
        client = pymongo.MongoClient("127.0.0.1")
        mongo_db = client["ebay"]
        device, l2_topo_type_01 = mongo_db["Device"], mongo_db["L2_Topo_Type_01"]
        device_obj = [{"_id": "d01", "name": "host7"}, {"_id": "d02", "name": "host8"}]
        interface_obj = [
            {
                "_id": "i01",
                "dataFlag": "NDP Table",
                "localDevId": "d01",
                "localIntfName": "TenGigabitEthernet1",
                "nbrDevId": "d02",
                "nbrIntfName": "TenGigabitEthernet2",
            },
        ]
        device.insert_many(device_obj)
        l2_topo_type_01.insert_many(interface_obj)
        responses.add(**self.sso_resp)
        responses.add(**self.interface_alert_resp0)
        message1 = self.test_data_set["interface_alert1"]
        message2 = self.test_data_set["interface_alert2"]
        message3 = self.test_data_set["interface_alert3"]
        message4 = self.test_data_set["interface_alert4"]
        message7 = self.test_data_set["interface_alert7"]
        message9 = self.test_data_set["interface_alert9"]
        alert1 = self.alert_parser.parse(message1)
        alert2 = self.alert_parser.parse(message2)
        alert3 = self.alert_parser.parse(message3)
        alert4 = self.alert_parser.parse(message4)
        alert7 = self.alert_parser.parse(message7)
        alert9 = self.alert_parser.parse(message9)
        handler = AlertMuteHandler()
        handled_alert1 = handler.handle(alert1)
        handled_alert2 = handler.handle(alert2)
        handled_alert3 = handler.handle(alert3)
        handled_alert4 = handler.handle(alert4)
        handled_alert7 = handler.handle(alert7)
        cache.delete(f"interface_info:{alert9['extra']}")
        handled_alert9 = handler.handle(alert9)
        self.assertEqual(handled_alert1["severity"], Event.HARMLESS)
        self.assertEqual(handled_alert2["severity"], Event.WARNING)
        log_msg2 = "This interface format:xxx1 does not exist in the ExtraInterfaceMap table"
        self.assertEqual(log_msg2, mock_logger.error.call_args_list[0].args[0])
        self.assertEqual(handled_alert3["severity"], Event.WARNING)
        self.assertEqual(handled_alert4["severity"], Event.WARNING)
        log_msg4 = "Appeared error:"
        self.assertEqual(log_msg4, mock_logger.error.call_args_list[1].args[0][:15])
        self.assertEqual(handled_alert7["severity"], Event.WARNING)
        interface_name1 = "host7:TenGigabitEthernet1,host8:TenGigabitEthernet2"
        interface_name2 = interface_name3 = interface_name4 = interface_name7 = ""
        self.assertEqual(handled_alert9["severity"], Event.WARNING)
        self.assertEqual(handled_alert1["related_interfaces"], interface_name1)
        self.assertEqual(handled_alert2["related_interfaces"], interface_name2)
        self.assertEqual(handled_alert3["related_interfaces"], interface_name3)
        self.assertEqual(handled_alert4["related_interfaces"], interface_name4)
        self.assertEqual(handled_alert7["related_interfaces"], interface_name7)

    @responses.activate
    @patch("gns_api.netbrain.logger")
    @mongomock.patch(servers=(("127.0.0.1", 27017),))
    def test_handle_neighbor_interface_mute_alert(self, mock_logger):
        InterfaceBase.objects.create(
            device_name="host7",
            name="TenGigabitEthernet1",
            mac_addr="70:61:7B:3A:69:88",
            cr_end_datetime="2022-01-31 18:00:00.000000",
            cr_number="cN001",
            is_maintain=1,
        )
        InterfaceBase.objects.create(
            device_name="host8", name="TenGigabitEthernet2", mac_addr="70:61:7B:3A:69:89", is_maintain=0
        )
        InterfaceBase.objects.create(
            device_name="host7", name="TenGigabitEthernet3", mac_addr="70:61:7B:3A:69:90", is_maintain=0
        )
        InterfaceBase.objects.create(
            device_name="host8", name="TenGigabitEthernet4", mac_addr="70:61:7B:3A:69:91", is_maintain=0
        )
        InterfaceBase.objects.create(
            device_name="host8", name="TenGigabitEthernet5", mac_addr="70:61:7B:3A:69:92", is_maintain=0
        )
        ExtraInterfaceMap.objects.create(extra_format="TenGigE", interface_format="TenGigabitEthernet")
        client = pymongo.MongoClient("127.0.0.1")
        mongo_db = client["ebay"]
        device, l2_topo_type_01 = mongo_db["Device"], mongo_db["L2_Topo_Type_01"]
        device_obj = [{"_id": "d01", "name": "host7"}, {"_id": "d02", "name": "host8"}]
        interface_obj = [
            {
                "_id": "i01",
                "dataFlag": "NDP Table",
                "localDevId": "d01",
                "localIntfName": "TenGigabitEthernet1",
                "nbrDevId": "d02",
                "nbrIntfName": "TenGigabitEthernet2",
            },
            {
                "_id": "i02",
                "dataFlag": "NDP Table",
                "localDevId": "d01",
                "localIntfName": "TenGigabitEthernet3",
                "nbrDevId": "d02",
                "nbrIntfName": "TenGigabitEthernet4",
            },
            {
                "_id": "i03",
                "dataFlag": "NDP Table",
                "localDevId": "d03",
                "localIntfName": "TenGigabitEthernet3",
                "nbrDevId": "d02",
                "nbrIntfName": "TenGigabitEthernet5",
            },
        ]
        device.insert_many(device_obj)
        l2_topo_type_01.insert_many(interface_obj)
        responses.add(**self.sso_resp)
        responses.add(**self.interface_alert_resp1)
        message5 = self.test_data_set["interface_alert5"]
        alert5 = self.alert_parser.parse(message5)
        handler = AlertMuteHandler()
        handled_alert5 = handler.handle(alert5)
        self.assertEqual(handled_alert5["severity"], Event.HARMLESS)
        interface_name5 = "host8:TenGigabitEthernet2,host7:TenGigabitEthernet1"
        self.assertEqual(handled_alert5["related_interfaces"], interface_name5)

        Device.objects.create(name="host7", dev_class="x", status=MAINTAIN, mgmt_ip="1.1.1.1")
        message6 = self.test_data_set["interface_alert6"]
        alert6 = self.alert_parser.parse(message6)
        handled_alert6 = handler.handle(alert6)
        self.assertEqual(handled_alert6["severity"], Event.HARMLESS)
        interface_name6 = "host8:TenGigabitEthernet4,host7:TenGigabitEthernet3"
        self.assertEqual(handled_alert6["related_interfaces"], interface_name6)

        message8 = self.test_data_set["interface_alert8"]
        alert8 = self.alert_parser.parse(message8)
        handled_alert8 = handler.handle(alert8)
        log_msg = "Not found neighbor device name,interface:host8--TenGigabitEthernet5,neighbor interface:d03--TenGigabitEthernet3"
        self.assertEqual(log_msg, mock_logger.error.call_args_list[0].args[0])
        self.assertEqual(handled_alert8["severity"], Event.WARNING)
        interface_name8 = "host8:TenGigabitEthernet5"
        self.assertEqual(handled_alert8["related_interfaces"], interface_name8)

    @responses.activate
    def test_aggregate_ap_alert_to_controller_event(self):
        Event.objects.create(
            network_code="network_code_0",
            hostname="controller_0",
            device_status="prod",
            console=Event.NETOPS,
            alert_source="",
            brief=settings.AP_DOWN_ALERT_TYPE,
            extra="",
            first_alert_time="2012-01-01 00:00:00",
            last_alert_time="2012-01-01 00:00:00",
            alerts=[],
            severity=Event.WARNING,
            message="xxx",
        )

        alert_0 = {
            "device": DeviceObj(
                1, "network_code_1", "host1", PROD, Device.Aruba_LWAP, "model0", "1.1.1.1", "controller_0"
            ),
            "severity": Event.WARNING,
            "message": "xx",
            "brief": settings.AP_DOWN_ALERT_TYPE,
            "console": Event.NETOPS,
            "alert_source": "",
            "time": "2012-01-01 00:00:00",
            "recovered": "",
            "extra": "",
            "tags": [],
            "original_alert": {},
            "original_message": "",
            "related_interfaces": "",
        }

        handled_alert_0 = AlertAssociationHandler.handle_issued_controller_downstream_ap_down_alert(alert_0)
        self.assertEqual("controller_0", handled_alert_0["device"].hostname)
        self.assertEqual("network_code_0", handled_alert_0["device"].network_code)
        self.assertEqual("prod", handled_alert_0["device"].device_status)

        alert_1 = {
            "device": DeviceObj(1, "network_code_2", "host2", PROD, Device.Aruba_WLC, "model0", "1.1.1.1", ""),
            "severity": Event.WARNING,
            "message": "xx",
            "brief": settings.AP_DOWN_ALERT_TYPE,
            "console": Event.NETOPS,
            "alert_source": "",
            "time": "2012-01-01 00:00:00",
            "recovered": "",
            "extra": "",
            "tags": [],
            "original_alert": {},
            "original_message": "",
            "related_interfaces": "",
        }

        handled_alert_1 = AlertAssociationHandler.handle_issued_controller_downstream_ap_down_alert(alert_1)
        self.assertEqual("host2", handled_alert_1["device"].hostname)
        self.assertEqual("network_code_2", handled_alert_1["device"].network_code)
        self.assertEqual("prod", handled_alert_1["device"].device_status)

        alert_2 = {
            "device": DeviceObj(1, "network_code_3", "host3", PROD, Device.Aruba_LWAP, "model0", "1.1.1.1", ""),
            "severity": Event.WARNING,
            "message": "xx",
            "brief": settings.AP_DOWN_ALERT_TYPE,
            "console": Event.NETOPS,
            "alert_source": "",
            "time": "2012-01-01 00:00:00",
            "recovered": "",
            "extra": "",
            "tags": [],
            "original_alert": {},
            "original_message": "",
            "related_interfaces": "",
        }

        handled_alert_2 = AlertAssociationHandler.handle_issued_controller_downstream_ap_down_alert(alert_2)
        self.assertEqual("host3", handled_alert_2["device"].hostname)
        self.assertEqual("network_code_3", handled_alert_2["device"].network_code)
        self.assertEqual("prod", handled_alert_2["device"].device_status)

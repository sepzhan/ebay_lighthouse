import json
import os
from unittest.mock import patch

from django.test import TestCase

from net_tools.interface_handler import (
    AsrIsrHandler,
    CatalystHandler,
    JuniperHandler,
    NexusCommonHandler,
    SwitchHandler,
)
from net_tools.models import InterfaceBase


class InterfaceTableConsumerTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_InterfaceConsumerTest.json")).read())
        interfaces = data["interface_bases"]
        cls.interface0 = InterfaceBase.objects.create(**interfaces[0])
        cls.interface1 = InterfaceBase.objects.create(**interfaces[1])

    def test_parser(self):
        intf_info = {
            "devName": "host0",
            "update_flag": 1,
            "interface-table": [
                {
                    "name": "GigabitEthernet0/0",
                    "description": "",
                    "status": "up/up",
                    "mac": "XXXXXXXXXXXX",
                    "vlan": "10",
                },
                {
                    "name": "GigabitEthernet0/1",
                    "description": "123",
                    "status": "administrativelydown/down",
                    "mac": "ZZZZZZZZZZZZ",
                    "vlan": "11",
                },
                {
                    "name": "e0/0",
                    "description": "TRUNK-aac1-4-cc01:Te1/14",
                    "status": "administrativelydown/down",
                    "mac": None,
                    "vlan": "",
                },
            ],
        }
        res = SwitchHandler.do_parse(intf_info)
        self.assertEqual("host0", res["dev_name"])
        self.assertEqual(3, len(res["interfaces"]))
        self.assertEqual("GigabitEthernet0/0", res["interfaces"][0]["name"])
        self.assertEqual("XX:XX:XX:XX:XX:XX", res["interfaces"][0]["mac_addr"])
        self.assertEqual("", res["interfaces"][0]["description"])
        self.assertEqual(True, res["interfaces"][0]["ad_status"])
        self.assertEqual(True, res["interfaces"][0]["op_status"])

        self.assertEqual("GigabitEthernet0/1", res["interfaces"][1]["name"])
        self.assertEqual("ZZ:ZZ:ZZ:ZZ:ZZ:ZZ", res["interfaces"][1]["mac_addr"])
        self.assertEqual("123", res["interfaces"][1]["description"])
        self.assertEqual(False, res["interfaces"][1]["ad_status"])
        self.assertEqual(False, res["interfaces"][1]["op_status"])

        self.assertEqual("e0/0", res["interfaces"][2]["name"])
        self.assertEqual("", res["interfaces"][2]["mac_addr"])
        self.assertEqual("TRUNK-aac1-4-cc01:Te1/14", res["interfaces"][2]["description"])
        self.assertEqual(False, res["interfaces"][2]["ad_status"])
        self.assertEqual(False, res["interfaces"][2]["op_status"])

    def test_juniper_parser(self):
        intf_info = {
            "devName": "ams10-br02",
            "update_flag": 3,
            "device_type": "juniper",
            "interface-table": [
                {
                    "name": "irb.1",
                    "status": "up/up",
                    "mac": "40a6.7795.3888",
                    "vlan": "111",
                    "description": None,
                    "l2_type": "access",
                    "module": None,
                    "ip": None,
                    "speed": None,
                    "duplex": None,
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "type": "logical",
                    "layer": "L3",
                },
                {
                    "name": "lo0",
                    "status": "up/up",
                    "mac": "40a6.7795.3889",
                    "vlan": None,
                    "description": None,
                    "l2_type": "trunk",
                    "module": None,
                    "ip": None,
                    "speed": "10Gbps",
                    "duplex": "fullDuplex",
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "type": "physical",
                },
            ],
        }
        res = JuniperHandler.do_parse(intf_info)
        self.assertEqual("ams10-br02", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))
        self.assertEqual("irb.1", res["interfaces"][0]["name"])
        self.assertEqual("40:A6:77:95:38:88", res["interfaces"][0]["mac_addr"])
        self.assertEqual("", res["interfaces"][0]["description"])
        self.assertEqual(True, res["interfaces"][0]["ad_status"])
        self.assertEqual(True, res["interfaces"][0]["op_status"])
        self.assertEqual("logical", res["interfaces"][0]["type"])
        self.assertEqual(None, res["interfaces"][0]["l2_type"])
        self.assertEqual(None, res["interfaces"][0]["speed"])
        self.assertEqual(None, res["interfaces"][0]["duplex"])
        self.assertEqual("L3", res["interfaces"][0]["layer"])

        self.assertEqual("lo0", res["interfaces"][1]["name"])
        self.assertEqual("40:A6:77:95:38:89", res["interfaces"][1]["mac_addr"])
        self.assertEqual("", res["interfaces"][1]["description"])
        self.assertEqual(True, res["interfaces"][1]["ad_status"])
        self.assertEqual(True, res["interfaces"][1]["op_status"])
        self.assertEqual("physical", res["interfaces"][1]["type"])
        self.assertEqual("trunk", res["interfaces"][1]["l2_type"])
        self.assertEqual("10Gbps/auto", res["interfaces"][1]["speed"])
        self.assertEqual("fullDuplex/auto", res["interfaces"][1]["duplex"])
        self.assertEqual("L2", res["interfaces"][1]["layer"])

    def test_catalyst9k_parser(self):
        intf_info = {
            "devName": "aac1-4-ca01",
            "update_flag": 3,
            "device_type": "catalyst9k",
            "interface-table": [
                {
                    "name": "GigabitEthernet0/0",
                    "status": "down/down",
                    "mac": "7035.09bb.a300",
                    "vlan": "1",
                    "description": None,
                    "layer": "L2",
                    "l2_type": "access",
                    "module": None,
                    "ip": None,
                    "speed": None,
                    "duplex": "unknown",
                    "config_duplex": "unknown",
                    "config_speed": None,
                    "type": "physical",
                },
                {
                    "name": "GigabitEthernet1/0/1",
                    "status": "up/down",
                    "mac": "7035.09bb.a301",
                    "vlan": "101",
                    "description": None,
                    "layer": None,
                    "l2_type": "access",
                    "module": None,
                    "ip": None,
                    "speed": "1000",
                    "duplex": "full",
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "type": "physical",
                },
            ],
        }
        res = CatalystHandler.do_parse(intf_info)
        self.assertEqual("aac1-4-ca01", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))
        self.assertEqual("GigabitEthernet0/0", res["interfaces"][0]["name"])
        self.assertEqual("70:35:09:BB:A3:00", res["interfaces"][0]["mac_addr"])
        self.assertEqual("", res["interfaces"][0]["description"])
        self.assertEqual(False, res["interfaces"][0]["ad_status"])
        self.assertEqual(False, res["interfaces"][0]["op_status"])
        self.assertEqual("physical", res["interfaces"][0]["type"])
        self.assertEqual("L2", res["interfaces"][0]["layer"])
        self.assertEqual("access", res["interfaces"][0]["l2_type"])
        self.assertEqual("None/None", res["interfaces"][0]["speed"])
        self.assertEqual("unknown/unknown", res["interfaces"][0]["duplex"])

        self.assertEqual("GigabitEthernet1/0/1", res["interfaces"][1]["name"])
        self.assertEqual("70:35:09:BB:A3:01", res["interfaces"][1]["mac_addr"])
        self.assertEqual("", res["interfaces"][1]["description"])
        self.assertEqual(True, res["interfaces"][1]["ad_status"])
        self.assertEqual(False, res["interfaces"][1]["op_status"])
        self.assertEqual("physical", res["interfaces"][1]["type"])
        self.assertEqual("", res["interfaces"][1]["layer"])
        self.assertEqual("access", res["interfaces"][1]["l2_type"])
        self.assertEqual("1000/auto", res["interfaces"][1]["speed"])
        self.assertEqual("full/auto", res["interfaces"][1]["duplex"])

    @patch("net_tools.utils.parse_tools.logger")
    def test_catalyst3k_parser(self, mock_logger):
        intf_info = {
            "devName": "hkg2-34-ca01",
            "update_flag": 3,
            "device_type": "catalyst3k",
            "interface-table": [
                {
                    "config_duplex": "fullDuplex",
                    "config_speed": None,
                    "description": None,
                    "duplex": "fullDuplex",
                    "ip": None,
                    "l2_type": "access",
                    "layer": "L2",
                    "mac": "700f.6ab7.db80",
                    "module": None,
                    "name": "GigabitEthernet0/0",
                    "speed": None,
                    "status": "down/down",
                    "type": "physical",
                    "vlan": "1",
                },
                {
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "description": "001D1",
                    "duplex": "auto",
                    "ip": None,
                    "l2_type": "access",
                    "layer": "xxx",
                    "mac": "700f.6ab7.db81",
                    "module": None,
                    "name": "GigabitEthernet1/0/1",
                    "speed": "auto",
                    "status": "down/down",
                    "type": "physical",
                    "vlan": "134",
                },
            ],
        }
        res = CatalystHandler.do_parse(intf_info)
        self.assertEqual("hkg2-34-ca01", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))

        self.assertEqual("GigabitEthernet0/0", res["interfaces"][0]["name"])
        self.assertEqual("70:0F:6A:B7:DB:80", res["interfaces"][0]["mac_addr"])
        self.assertEqual("", res["interfaces"][0]["description"])
        self.assertEqual(False, res["interfaces"][0]["ad_status"])
        self.assertEqual(False, res["interfaces"][0]["op_status"])
        self.assertEqual("physical", res["interfaces"][0]["type"])
        self.assertEqual("L2", res["interfaces"][0]["layer"])
        self.assertEqual("access", res["interfaces"][0]["l2_type"])
        self.assertEqual("None/None", res["interfaces"][0]["speed"])
        self.assertEqual("fullDuplex/fullDuplex", res["interfaces"][0]["duplex"])

        self.assertEqual("GigabitEthernet1/0/1", res["interfaces"][1]["name"])
        self.assertEqual("70:0F:6A:B7:DB:81", res["interfaces"][1]["mac_addr"])
        self.assertEqual("001D1", res["interfaces"][1]["description"])
        self.assertEqual(False, res["interfaces"][1]["ad_status"])
        self.assertEqual(False, res["interfaces"][1]["op_status"])
        self.assertEqual("physical", res["interfaces"][1]["type"])
        self.assertEqual("", res["interfaces"][1]["layer"])
        log_msg = f'{intf_info["devName"]}--{intf_info["interface-table"][1]["name"]} layer format error, layer is invalid: {intf_info["interface-table"][1]["layer"]}'
        self.assertEqual(log_msg, mock_logger.error.call_args_list[0].args[0])
        self.assertEqual("access", res["interfaces"][1]["l2_type"])
        self.assertEqual("auto/auto", res["interfaces"][1]["speed"])
        self.assertEqual("auto/auto", res["interfaces"][1]["duplex"])

    def test_catalyst4k_parser(self):
        intf_info = {
            "devName": "sjl1-2-cd01",
            "update_flag": 3,
            "device_type": "catalyst4k",
            "interface-table": [
                {
                    "name": "Loopback0",
                    "status": "up/up",
                    "mac": None,
                    "vlan": None,
                    "description": "Loopback-sjl1-2-cd01",
                    "layer": "L3",
                    "l2_type": None,
                    "module": None,
                    "ip": "10.246.100.203",
                    "speed": None,
                    "duplex": None,
                    "config_duplex": None,
                    "config_speed": None,
                    "type": "logical",
                },
                {
                    "name": "Port-channel10",
                    "status": "up/up",
                    "mac": "003a.7d28.6540",
                    "vlan": "all",
                    "description": "CHANN-sjl1-2-cd02",
                    "layer": "L2",
                    "l2_type": "trunk",
                    "module": None,
                    "ip": None,
                    "speed": "10G",
                    "duplex": "full",
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "type": "logical",
                },
            ],
        }
        res = CatalystHandler.do_parse(intf_info)
        self.assertEqual("sjl1-2-cd01", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))

        self.assertEqual("Loopback0", res["interfaces"][0]["name"])
        self.assertEqual("", res["interfaces"][0]["mac_addr"])
        self.assertEqual("Loopback-sjl1-2-cd01", res["interfaces"][0]["description"])
        self.assertEqual(True, res["interfaces"][0]["ad_status"])
        self.assertEqual(True, res["interfaces"][0]["op_status"])
        self.assertEqual("logical", res["interfaces"][0]["type"])
        self.assertEqual("L3", res["interfaces"][0]["layer"])
        self.assertEqual(None, res["interfaces"][0]["l2_type"])
        self.assertEqual("None/None", res["interfaces"][0]["speed"])
        self.assertEqual("None/None", res["interfaces"][0]["duplex"])

        self.assertEqual("Port-channel10", res["interfaces"][1]["name"])
        self.assertEqual("00:3A:7D:28:65:40", res["interfaces"][1]["mac_addr"])
        self.assertEqual("CHANN-sjl1-2-cd02", res["interfaces"][1]["description"])
        self.assertEqual(True, res["interfaces"][1]["ad_status"])
        self.assertEqual(True, res["interfaces"][1]["op_status"])
        self.assertEqual("logical", res["interfaces"][1]["type"])
        self.assertEqual("L2", res["interfaces"][1]["layer"])
        self.assertEqual("trunk", res["interfaces"][1]["l2_type"])
        self.assertEqual("10G/auto", res["interfaces"][1]["speed"])
        self.assertEqual("full/auto", res["interfaces"][1]["duplex"])

    def test_asr9k_parser(self):
        intf_info = {
            "devName": "hkg0-br02",
            "update_flag": 3,
            "device_type": "asr9k",
            "interface-table": [
                {
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "description": "LOOP0-hkg0-br02",
                    "duplex": None,
                    "ip": "10.242.216.36",
                    "l2_type": None,
                    "layer": "L3",
                    "mac": None,
                    "module": None,
                    "name": "Loopback0",
                    "speed": None,
                    "status": "up/up",
                    "type": "logical",
                    "vlan": None,
                },
                {
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "description": None,
                    "duplex": "Full-duplex",
                    "ip": None,
                    "l2_type": None,
                    "layer": "L3",
                    "mac": "b026.8075.8b2a",
                    "module": "ASR9001-RP",
                    "name": "MgmtEth0/RSP0/CPU0/0",
                    "speed": "0Kb/s",
                    "status": "down/down",
                    "type": "physical",
                    "vlan": None,
                },
            ],
        }
        res = AsrIsrHandler.do_parse(intf_info)
        self.assertEqual("hkg0-br02", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))

        self.assertEqual("Loopback0", res["interfaces"][0]["name"])
        self.assertEqual("", res["interfaces"][0]["mac_addr"])
        self.assertEqual("LOOP0-hkg0-br02", res["interfaces"][0]["description"])
        self.assertEqual(True, res["interfaces"][0]["ad_status"])
        self.assertEqual(True, res["interfaces"][0]["op_status"])
        self.assertEqual("logical", res["interfaces"][0]["type"])
        self.assertEqual("L3", res["interfaces"][0]["layer"])
        self.assertEqual(None, res["interfaces"][0]["l2_type"])
        self.assertEqual("None/auto", res["interfaces"][0]["speed"])
        self.assertEqual("None/auto", res["interfaces"][0]["duplex"])

        self.assertEqual("MgmtEth0/RSP0/CPU0/0", res["interfaces"][1]["name"])
        self.assertEqual("B0:26:80:75:8B:2A", res["interfaces"][1]["mac_addr"])
        self.assertEqual("", res["interfaces"][1]["description"])
        self.assertEqual(False, res["interfaces"][1]["ad_status"])
        self.assertEqual(False, res["interfaces"][1]["op_status"])
        self.assertEqual("physical", res["interfaces"][1]["type"])
        self.assertEqual("L3", res["interfaces"][1]["layer"])
        self.assertEqual(None, res["interfaces"][1]["l2_type"])
        self.assertEqual("0Kb/s/auto", res["interfaces"][1]["speed"])
        self.assertEqual("Full-duplex/auto", res["interfaces"][1]["duplex"])

    def test_isr4k_parser(self):
        intf_info = {
            "devName": "PVG6-wr02",
            "update_flag": 3,
            "device_type": "isr4k",
            "interface-table": [
                {
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "description": None,
                    "duplex": "unknown",
                    "ip": None,
                    "l2_type": "access",
                    "layer": "L3",
                    "mac": "5c71.0d7d.1240",
                    "module": "ISR4451-X/K9",
                    "name": "GigabitEthernet0/0/0",
                    "speed": None,
                    "status": "down/down",
                    "type": "physical",
                    "vlan": "1",
                },
                {
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "description": "HUB-pvg0-wr04:0/0/0/1-CT:M1314480",
                    "duplex": "fullDuplex",
                    "ip": "10.252.134.30",
                    "l2_type": "access",
                    "layer": "L3",
                    "mac": "5c71.0d7d.1241",
                    "module": "ISR4451-X/K9",
                    "name": "GigabitEthernet0/0/1",
                    "speed": None,
                    "status": "up/up",
                    "type": "physical",
                    "vlan": "1",
                },
            ],
        }
        res = AsrIsrHandler.do_parse(intf_info)
        self.assertEqual("PVG6-wr02", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))

        self.assertEqual("GigabitEthernet0/0/0", res["interfaces"][0]["name"])
        self.assertEqual("5C:71:0D:7D:12:40", res["interfaces"][0]["mac_addr"])
        self.assertEqual("", res["interfaces"][0]["description"])
        self.assertEqual(False, res["interfaces"][0]["ad_status"])
        self.assertEqual(False, res["interfaces"][0]["op_status"])
        self.assertEqual("physical", res["interfaces"][0]["type"])
        self.assertEqual("L3", res["interfaces"][0]["layer"])
        self.assertEqual("access", res["interfaces"][0]["l2_type"])
        self.assertEqual("None/auto", res["interfaces"][0]["speed"])
        self.assertEqual("unknown/auto", res["interfaces"][0]["duplex"])

        self.assertEqual("GigabitEthernet0/0/1", res["interfaces"][1]["name"])
        self.assertEqual("5C:71:0D:7D:12:41", res["interfaces"][1]["mac_addr"])
        self.assertEqual("HUB-pvg0-wr04:0/0/0/1-CT:M1314480", res["interfaces"][1]["description"])
        self.assertEqual(True, res["interfaces"][1]["ad_status"])
        self.assertEqual(True, res["interfaces"][1]["op_status"])
        self.assertEqual("physical", res["interfaces"][1]["type"])
        self.assertEqual("L3", res["interfaces"][1]["layer"])
        self.assertEqual("access", res["interfaces"][1]["l2_type"])
        self.assertEqual("None/auto", res["interfaces"][1]["speed"])
        self.assertEqual("fullDuplex/auto", res["interfaces"][1]["duplex"])

    def test_nexus_common_parser(self):
        intf_info = {
            "devName": "slc7-ma1005",
            "interface-table": [
                {
                    "name": "Ethernet1/1",
                    "status": "up/up",
                    "mac": "6412.25ac.e328",
                    "vlan": "961",
                    "description": "slc-ucsvip-001-b-mgmt",
                    "layer": "L2",
                    "l2_type": "access",
                    "module": "N3K-C3048TP-1GE",
                    "ip": "None",
                    "speed": "1000",
                    "duplex": "full",
                    "config_duplex": "auto",
                    "config_speed": "auto",
                    "type": "physical",
                }
            ],
            "update_flag": 3,
            "device_type": "nexus3k",
        }
        res = NexusCommonHandler.do_parse(intf_info)
        self.assertEqual("slc7-ma1005", res["dev_name"])
        self.assertEqual(1, len(res["interfaces"]))
        self.assertEqual("Ethernet1/1", res["interfaces"][0]["name"])
        self.assertEqual("64:12:25:AC:E3:28", res["interfaces"][0]["mac_addr"])
        self.assertEqual("slc-ucsvip-001-b-mgmt", res["interfaces"][0]["description"])
        self.assertEqual(True, res["interfaces"][0]["ad_status"])
        self.assertEqual(True, res["interfaces"][0]["op_status"])
        self.assertEqual("physical", res["interfaces"][0]["type"])
        self.assertEqual("access", res["interfaces"][0]["l2_type"])
        self.assertEqual("1000/auto", res["interfaces"][0]["speed"])
        self.assertEqual("full/auto", res["interfaces"][0]["duplex"])
        self.assertEqual("L2", res["interfaces"][0]["layer"])

    def test_filter(self):
        intf_info = {
            "dev_name": "host0",
            "update_flag": InterfaceBase.NORMAL,
            "interfaces": [
                {
                    "name": "GigabitEthernet0/0",
                    "description": "",
                    "ad_status": True,
                    "op_status": True,
                    "mac_addr": "XXXX",
                },
                {
                    "name": "GigabitEthernet0/1",
                    "description": "123",
                    "ad_status": False,
                    "op_status": False,
                    "mac_addr": "ZZZZ",
                },
                {
                    "name": "e0/0",
                    "description": "TRUNK-aac1-4-cc01:Te1/14",
                    "ad_status": False,
                    "op_status": False,
                    "mac_addr": "YYYY",
                },
            ],
        }

        res = SwitchHandler.do_filter(intf_info)
        self.assertEqual("host0", res["dev_name"])
        self.assertEqual(2, len(res["interfaces"]))
        self.assertEqual("GigabitEthernet0/0", res["interfaces"][0]["name"])
        self.assertEqual("XXXX", res["interfaces"][0]["mac_addr"])
        self.assertEqual("", res["interfaces"][0]["description"])
        self.assertEqual(True, res["interfaces"][0]["ad_status"])
        self.assertEqual(True, res["interfaces"][0]["op_status"])
        self.assertEqual(InterfaceBase.NORMAL, res["update_flag"])

        self.assertEqual("GigabitEthernet0/1", res["interfaces"][1]["name"])
        self.assertEqual("ZZZZ", res["interfaces"][1]["mac_addr"])
        self.assertEqual("123", res["interfaces"][1]["description"])
        self.assertEqual(False, res["interfaces"][1]["ad_status"])
        self.assertEqual(False, res["interfaces"][1]["op_status"])

    def test_handler(self):
        interface_info = {
            "dev_name": "host0",
            "update_flag": InterfaceBase.NORMAL,
            "interfaces": [
                {
                    "mac_addr": "XXXX",
                    "op_status": True,
                    "ad_status": True,
                    "name": "e0/0",
                    "description": "123",
                    "layer": "L2",
                    "module": "",
                    "type": "physical",
                    "l2_type": "access",
                    "speed": "",
                    "duplex": "",
                    "vlan_list": "",
                    "location": "",
                    "ip_addr": "1.1.1.1",
                },
                {
                    "mac_addr": "ZZZZ",
                    "op_status": True,
                    "ad_status": True,
                    "name": "e0/2",
                    "description": "456",
                    "layer": "L2",
                    "module": "",
                    "type": "physical",
                    "l2_type": "access",
                    "speed": "",
                    "duplex": "",
                    "vlan_list": "",
                    "location": "",
                    "ip_addr": "1.1.1.2",
                },
            ],
        }
        SwitchHandler.do_update(interface_info)
        self.assertEqual(True, InterfaceBase.objects.filter(device_name="host0", name="e0/0", mac_addr="XXXX").exists())
        intf_1 = InterfaceBase.objects.filter(device_name="host0", name="e0/0", mac_addr="XXXX").first()
        first_update_time = intf_1.last_updated
        self.assertEqual(False, intf_1.is_expired)

        self.assertEqual(True, InterfaceBase.objects.filter(device_name="host0", name="e0/2", mac_addr="ZZZZ").exists())
        intf_2 = InterfaceBase.objects.filter(device_name="host0", name="e0/2", mac_addr="ZZZZ").first()
        self.assertEqual(False, intf_2.is_expired)

        self.assertEqual(
            False, InterfaceBase.objects.filter(device_name="host0", name="e0/1", mac_addr="YYYY").exists()
        )

        SwitchHandler.do_update(interface_info)
        intf_2 = InterfaceBase.objects.filter(device_name="host0", name="e0/0", mac_addr="XXXX").first()
        self.assertNotEqual(first_update_time, intf_2.last_updated)
        obj_count = InterfaceBase.objects.filter(device_name="host0", name="e0/0", mac_addr="XXXX").count()
        self.assertEqual(1, obj_count)

# coding:utf-8
__author__ = "cwang14"

import json
import os

from django.test import TestCase

from lighthouse import const
from net_tools.models import InterfaceBase
from network.models import Device, Model, Module
from network.pipeline import ApControllerRelationPipeline, ApSwitchRelationPipeline

base_dir = os.path.dirname(__file__)
with open(os.path.join(base_dir, "data_DeviceFields.json"), "r") as f:
    loaded_data = json.load(f)


class TestSyncInterfaceModuleNum(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{const.PROJECT_NAME}/api/v1/network/device/"
        data = loaded_data["TestSyncInterfaceModuleNum"]
        devices = data["devices"]
        modules = data["modules"]
        interfaces = data["interfaces"]
        models = data["models"]
        cls.dev_name0 = devices[0]["name"]
        cls.dev_name1 = devices[1]["name"]
        for md in modules:
            Module.objects.create(**md)
        for mod in models:
            Model.objects.create(**mod)

        cls.dev0 = Device.objects.create(**devices[0])
        cls.dev1 = Device.objects.create(**devices[1])

        for intf in interfaces:
            InterfaceBase.objects.create(**intf)

    def test_get_intf_module_num(self):
        resp = self.client.get(f"{self.base_url}{self.dev0.id}/")
        self.assertEqual(1, resp.data["interface_num"])
        self.assertEqual(2, resp.data["module_num"])
        resp = self.client.get(f"{self.base_url}{self.dev1.id}/")
        self.assertEqual(1, resp.data["interface_num"])
        self.assertEqual(0, resp.data["module_num"])


class TestApControllerRelation(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{const.PROJECT_NAME}/api/v1/network/device/"
        data = loaded_data["TestApControllerRelation"]
        models = data["models"]
        for mod in models:
            Model.objects.create(**mod)
        cls.controller0 = Device.objects.create(**data["devices"][0])
        cls.controller1 = Device.objects.create(**data["devices"][1])
        cls.controller0_ip = "1.1.1.1"
        cls.controller1_ip = "1.1.1.2"
        cls.ap0 = Device.objects.create(**data["devices"][2])
        cls.ap1 = Device.objects.create(**data["devices"][3])
        cls.ap2 = Device.objects.create(**data["devices"][4])

    def test_ap_controller_relation_sync_up(self):
        ap_controller_infos = [
            {
                "ap_info": [
                    {"ap_name": "ap0", "controller_ip": "1.1.1.1"},
                    {"ap_name": "ap1", "controller_ip": "1.1.1.1"},
                    {"ap_name": "ap2", "controller_ip": "1.1.1.2"},
                ],
                "controller_name": "controller0",
                "ap_count": 2,
            },
            {
                "ap_info": [
                    {"ap_name": "ap0", "controller_ip": "1.1.1.1"},
                    {"ap_name": "ap1", "controller_ip": "1.1.1.1"},
                    {"ap_name": "ap2", "controller_ip": "1.1.1.2"},
                ],
                "controller_name": "controller1",
                "ap_count": 1,
            },
        ]
        for ap_controller_info in ap_controller_infos:
            ApControllerRelationPipeline.do_handle(ap_controller_info)
        controller = Device.objects.filter(name=self.controller0.name).first()
        self.assertEqual(2, controller.wlc_connected_ap_num)
        ap0 = Device.objects.filter(name=self.ap0.name).first()
        ap1 = Device.objects.filter(name=self.ap1.name).first()
        self.assertEqual(self.controller0_ip, ap0.controller_ip)
        self.assertEqual(self.controller0_ip, ap1.controller_ip)

        resp = self.client.get(self.base_url)
        self.assertEqual(5, len(resp.data["results"]))
        result = resp.data["results"]

        self.assertEqual(self.controller0_ip, result[1]["controller_ip"])
        self.assertEqual(self.controller0_ip, result[2]["controller_ip"])
        self.assertEqual(2, result[4]["wlc_connected_ap_num"])

        resp = self.client.get(self.base_url)
        self.assertEqual("1.1.1.2", resp.data["results"][0]["controller_ip"])
        self.assertEqual("1.1.1.1", resp.data["results"][1]["controller_ip"])
        self.assertEqual("1.1.1.1", resp.data["results"][2]["controller_ip"])
        self.assertEqual("controller1", resp.data["results"][0]["controller_name"])
        self.assertEqual("controller0", resp.data["results"][1]["controller_name"])
        self.assertEqual("controller0", resp.data["results"][2]["controller_name"])


class TestApSwitchRelation(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{const.PROJECT_NAME}/api/v1/network/device/"
        data = loaded_data["TestApSwitchRelation"]
        models = data["models"]
        for mod in models:
            Model.objects.create(**mod)
        cls.switch0 = Device.objects.create(**data["devices"][0])
        cls.ap0 = Device.objects.create(**data["devices"][1])
        cls.ap1 = Device.objects.create(**data["devices"][2])

    def test_ap_switch_relation_sync_up(self):
        ap_switch_info = {
            "controller_name": "controllerxxx",
            "ap_switch_list": [
                {"ap_name": "ap0", "switch_name": "switch0", "switch_port": "e0/0"},
                {"ap_name": "ap1", "switch_name": "switch0", "switch_port": "e0/1"},
            ],
        }
        ApSwitchRelationPipeline.do_handle(ap_switch_info)
        qt = Device.objects.filter(uplink_hostname=self.switch0.name)
        self.assertEqual(2, qt.count())
        qt = Device.objects.filter(uplink_interface="e0/1")
        self.assertEqual(1, qt.count())
        qt = Device.objects.filter(uplink_interface="e0/0")
        self.assertEqual(1, qt.count())
        resp = self.client.get(self.base_url)
        self.assertEqual("e0/1", resp.data["results"][0]["uplink_interface"])
        self.assertEqual("switch0", resp.data["results"][0]["uplink_hostname"])
        self.assertEqual("e0/0", resp.data["results"][1]["uplink_interface"])
        self.assertEqual("switch0", resp.data["results"][1]["uplink_hostname"])

        resp = self.client.get(f"{self.base_url}{self.switch0.id}/")
        self.assertEqual(2, resp.data["switch_connected_ap_num"])

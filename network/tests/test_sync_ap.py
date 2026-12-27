# coding:utf-8
__author__ = "cwang14"

import json
import os
from collections import namedtuple
from unittest.mock import patch

import requests
import responses
from django.conf import settings
from django.test import TestCase
from freezegun import freeze_time

from network.models import Device, Location, Model
from network.utils.exception import RegionCanNotReach

# monkey patch the setting for retry delay
settings.AIRWAVE_DELAY_SECONDS = 0
from network.tasks.sync_ap_task import (
    _filter_hostname_invalid_ap,
    _filter_no_net_code_ap,
)
from network.utils.aruba import (
    add_ap_device_handler,
    category_dev,
    get_first_unique_ap_device,
    update_ap_device_handler,
)
from utils.aruba_api import ApOrController, fetch_ap_list


class ApSyncTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_ApSync.json")).read())
        devices = data["devices"]
        locations = data["locations"]
        device_models = data["device_models"]
        cls.response_body = data["response_body"]
        for loc in locations:
            Location.objects.create(**loc)
        for model in device_models:
            Model.objects.create(**model)
        for dev in devices:
            Device.objects.create(**dev)

        cls.ap_or_controller = namedtuple(
            "ap_or_controller",
            [
                "location",
                "dev_class",
                "name",
                "mgmt_ip",
                "model",
                "serial_number",
                "vendor",
                "firmware_version",
                "mgmt_mac",
            ],
        )

    def test_category_dev(self):
        ap_list = [
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx1", "1.1.1.1", "m", "1111", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx2", "2.2.2.1", "m", "2222", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx3", "3.3.3.3", "m", "3333", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx4", "4.4.4.4", "m", "5555", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "pvg0-eee", "12.12.12.12", "m", "11111111", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "pvg0-ddd", "11.11.11.11", "m", "12121212", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "pvg0-fff", "14.14.14.14", "m", "13131313", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "pvg0-ggg", "13.13.13.13", "m", "14141414", "vendor1", "version_1", "xxx"
            ),
        ]

        reached_device = Device.objects.filter(location_id__in=[1, 2])
        add_dev, update_dev, miss_dev, decom_dev, ignore_dev = category_dev(ap_list, reached_device)
        self.assertEqual(1, len(ignore_dev))

        self.assertEqual(2, len(add_dev))
        self.assertEqual("3.3.3.3", add_dev[0].mgmt_ip)
        self.assertEqual("lvs1", add_dev[0].location)
        self.assertEqual("Aruba LWAP", add_dev[0].dev_class)
        self.assertEqual("lvs1-xx3", add_dev[0].name)
        self.assertEqual("m", add_dev[0].model)
        self.assertEqual("3333", add_dev[0].serial_number)
        self.assertEqual("vendor1", add_dev[0].vendor)
        self.assertEqual("version_1", add_dev[0].firmware_version)
        self.assertEqual("xxx", add_dev[0].mgmt_mac)

        self.assertEqual("4.4.4.4", add_dev[1].mgmt_ip)
        self.assertEqual("lvs1", add_dev[1].location)
        self.assertEqual("Aruba LWAP", add_dev[1].dev_class)
        self.assertEqual("lvs1-xx4", add_dev[1].name)
        self.assertEqual("m", add_dev[1].model)
        self.assertEqual("5555", add_dev[1].serial_number)
        self.assertEqual("vendor1", add_dev[1].vendor)
        self.assertEqual("version_1", add_dev[1].firmware_version)
        self.assertEqual("xxx", add_dev[1].mgmt_mac)

        self.assertEqual(5, len(update_dev))
        self.assertEqual("2.2.2.1", update_dev[0].mgmt_ip)
        self.assertEqual("lvs1", update_dev[0].location)
        self.assertEqual("Aruba LWAP", update_dev[0].dev_class)
        self.assertEqual("lvs1-xx2", update_dev[0].name)
        self.assertEqual("m", update_dev[0].model)
        self.assertEqual("2222", update_dev[0].serial_number)
        self.assertEqual("vendor1", update_dev[0].vendor)
        self.assertEqual("version_1", update_dev[0].firmware_version)
        self.assertEqual("xxx", update_dev[0].mgmt_mac)

        self.assertEqual("12.12.12.12", update_dev[1].mgmt_ip)
        self.assertEqual("lvs1", update_dev[1].location)
        self.assertEqual("Aruba LWAP", update_dev[1].dev_class)
        self.assertEqual("pvg0-eee", update_dev[1].name)
        self.assertEqual("m", update_dev[1].model)
        self.assertEqual("11111111", update_dev[1].serial_number)
        self.assertEqual("vendor1", update_dev[1].vendor)
        self.assertEqual("version_1", update_dev[1].firmware_version)
        self.assertEqual("xxx", update_dev[1].mgmt_mac)

        self.assertEqual("11.11.11.11", update_dev[2].mgmt_ip)
        self.assertEqual("lvs1", update_dev[2].location)
        self.assertEqual("Aruba LWAP", update_dev[2].dev_class)
        self.assertEqual("pvg0-ddd", update_dev[2].name)
        self.assertEqual("m", update_dev[2].model)
        self.assertEqual("12121212", update_dev[2].serial_number)
        self.assertEqual("vendor1", update_dev[2].vendor)
        self.assertEqual("version_1", update_dev[2].firmware_version)
        self.assertEqual("xxx", update_dev[2].mgmt_mac)

        self.assertEqual("14.14.14.14", update_dev[3].mgmt_ip)
        self.assertEqual("lvs1", update_dev[3].location)
        self.assertEqual("Aruba LWAP", update_dev[3].dev_class)
        self.assertEqual("pvg0-fff", update_dev[3].name)
        self.assertEqual("m", update_dev[3].model)
        self.assertEqual("13131313", update_dev[3].serial_number)
        self.assertEqual("vendor1", update_dev[3].vendor)
        self.assertEqual("version_1", update_dev[3].firmware_version)
        self.assertEqual("xxx", update_dev[3].mgmt_mac)

        self.assertEqual("13.13.13.13", update_dev[4].mgmt_ip)
        self.assertEqual("lvs1", update_dev[4].location)
        self.assertEqual("Aruba LWAP", update_dev[4].dev_class)
        self.assertEqual("pvg0-ggg", update_dev[4].name)
        self.assertEqual("m", update_dev[4].model)
        self.assertEqual("14141414", update_dev[4].serial_number)
        self.assertEqual("vendor1", update_dev[4].vendor)
        self.assertEqual("version_1", update_dev[4].firmware_version)
        self.assertEqual("xxx", update_dev[4].mgmt_mac)

        self.assertEqual(2, len(miss_dev))
        self.assertIn({"name": "pvg0-xx0", "serial_number": "7777"}, miss_dev)
        self.assertIn({"name": "lvs1-xx5", "serial_number": "6666"}, miss_dev)

        self.assertEqual(5, len(decom_dev))
        self.assertEqual({"name": "lvs1-xx4", "serial_number": "4444"}, decom_dev[0])
        self.assertEqual({"name": "pvg0-eee", "serial_number": "12121212"}, decom_dev[1])
        self.assertEqual({"name": "pvg0-ddd", "serial_number": "11111111"}, decom_dev[2])
        self.assertEqual({"name": "pvg0-ggg", "serial_number": "14141414"}, decom_dev[3])
        self.assertEqual({"name": "pvg0-fff", "serial_number": "13131313"}, decom_dev[4])

    def test_category_dev_not_reach_region(self):
        ap_list = [
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx1", "1.1.1.1", "m", "1111", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx2", "2.2.2.1", "m", "2222", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx3", "3.3.3.3", "m", "3333", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx4", "4.4.4.4", "m", "5555", "vendor1", "version_1", "xxx"
            ),
        ]
        # not reach region id 2
        reached_device = Device.objects.filter(location_id__in=[1])
        add_dev, update_dev, miss_dev, decom_dev, ignore_dev = category_dev(ap_list, reached_device)
        self.assertEqual(1, len(ignore_dev))

        self.assertEqual(2, len(add_dev))
        self.assertEqual("3.3.3.3", add_dev[0].mgmt_ip)
        self.assertEqual("lvs1", add_dev[0].location)
        self.assertEqual("Aruba LWAP", add_dev[0].dev_class)
        self.assertEqual("lvs1-xx3", add_dev[0].name)
        self.assertEqual("m", add_dev[0].model)
        self.assertEqual("3333", add_dev[0].serial_number)
        self.assertEqual("vendor1", add_dev[0].vendor)
        self.assertEqual("version_1", add_dev[0].firmware_version)
        self.assertEqual("xxx", add_dev[0].mgmt_mac)

        self.assertEqual("4.4.4.4", add_dev[1].mgmt_ip)
        self.assertEqual("lvs1", add_dev[1].location)
        self.assertEqual("Aruba LWAP", add_dev[1].dev_class)
        self.assertEqual("lvs1-xx4", add_dev[1].name)
        self.assertEqual("m", add_dev[1].model)
        self.assertEqual("5555", add_dev[1].serial_number)
        self.assertEqual("vendor1", add_dev[1].vendor)
        self.assertEqual("version_1", add_dev[1].firmware_version)
        self.assertEqual("xxx", add_dev[1].mgmt_mac)

        self.assertEqual(1, len(update_dev))
        self.assertEqual("2.2.2.1", update_dev[0].mgmt_ip)
        self.assertEqual("lvs1", update_dev[0].location)
        self.assertEqual("Aruba LWAP", update_dev[0].dev_class)
        self.assertEqual("lvs1-xx2", update_dev[0].name)
        self.assertEqual("m", update_dev[0].model)
        self.assertEqual("2222", update_dev[0].serial_number)
        self.assertEqual("vendor1", update_dev[0].vendor)
        self.assertEqual("version_1", update_dev[0].firmware_version)
        self.assertEqual("xxx", update_dev[0].mgmt_mac)

        self.assertEqual(1, len(miss_dev))
        self.assertIn({"name": "lvs1-xx5", "serial_number": "6666"}, miss_dev)

        self.assertEqual(1, len(decom_dev))
        self.assertEqual({"name": "lvs1-xx4", "serial_number": "4444"}, decom_dev[0])

    def test_add_ap_device_handler(self):
        add_dev = [
            ApOrController(
                "lvs1",
                "Aruba LWAP",
                "lvs-001",
                "21.21.21.21",
                "m",
                "serial_number1",
                "vendor",
                "firmware_version",
                "mgmt_mac",
            ),
            ApOrController(
                "lvs1",
                "Aruba LWAP",
                "lvs-002",
                "22.22.22.22",
                "m2",
                "serial_number2",
                "vendor",
                "firmware_version",
                "mgmt_mac",
            ),
        ]
        loc_net_code_id_map = {"lvs1": 1}
        model_pid_id_map = {"m": 1}
        add_ap_device_handler(add_dev, loc_net_code_id_map, model_pid_id_map)
        dev1_qs = Device.objects.filter(name="lvs-001")
        self.assertEqual(1, dev1_qs.count())

        dev1 = dev1_qs.first()
        self.assertEqual(1, dev1.device_model_id)
        self.assertEqual(1, dev1.location_id)
        self.assertEqual("mgmt_mac", dev1.mgmt_mac)
        self.assertEqual("firmware_version", dev1.firmware_version)
        self.assertEqual("vendor", dev1.vendor)
        self.assertEqual("mgmt_mac", dev1.mgmt_mac)
        self.assertEqual("serial_number1", dev1.serial_number)
        self.assertEqual("21.21.21.21", dev1.mgmt_ip)
        self.assertEqual("Aruba LWAP", dev1.dev_class)

        self.assertEqual(1, Model.objects.filter(pid="m2").count())
        dev2_qs = Device.objects.filter(name="lvs-002")
        dev2 = dev2_qs.first()
        self.assertIn("m2", model_pid_id_map.keys())
        self.assertEqual("mgmt_mac", dev2.mgmt_mac)
        self.assertEqual("firmware_version", dev2.firmware_version)
        self.assertEqual("vendor", dev2.vendor)
        self.assertEqual("mgmt_mac", dev2.mgmt_mac)
        self.assertEqual("serial_number2", dev2.serial_number)
        self.assertEqual("22.22.22.22", dev2.mgmt_ip)
        self.assertEqual("Aruba LWAP", dev2.dev_class)

    def test_update_ap_device_handler(self):

        # update exist prod
        ap_or_controller = namedtuple(
            "ap_or_controller",
            [
                "location",
                "dev_class",
                "name",
                "mgmt_ip",
                "model",
                "serial_number",
                "vendor",
                "firmware_version",
                "mgmt_mac",
            ],
        )
        update_dev = [
            ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx2", "2.2.2.2", "m3", "2222", "vendor", "firmware_version", "mgmt_mac"
            )
        ]
        loc_net_code_id_map = {"lvs1": 1}
        model_pid_id_map = {"m": 1, "m1": 2}
        dev = Device.objects.filter(name="lvs1-xx2").first()
        fake_now = "2020-01-01 00:00:10+00:00"
        self.assertNotEqual(fake_now, str(dev.last_updated))
        with freeze_time(fake_now):
            update_ap_device_handler(update_dev, loc_net_code_id_map, model_pid_id_map)
        dev_qs = Device.objects.filter(name="lvs1-xx2")
        self.assertEqual(1, dev_qs.count())
        dev = dev_qs.first()
        self.assertEqual(1, dev.location_id)
        self.assertEqual("firmware_version", dev.firmware_version)
        self.assertEqual("vendor", dev.vendor)
        self.assertEqual("2.2.2.2", dev.mgmt_ip)
        self.assertEqual("mgmt_mac", dev.mgmt_mac)
        self.assertEqual("2222", dev.serial_number)
        self.assertIn("m3", model_pid_id_map.keys())
        self.assertEqual("Aruba LWAP", dev.dev_class)
        self.assertEqual(1, Model.objects.filter(pid="m3").count())
        self.assertEqual(fake_now, str(dev.last_updated))

        # same SN, then just update info, the status whill change from decom -> prod
        update_dev = [
            ap_or_controller(
                "lvs1",
                "Aruba LWAP",
                "pvg0-ccc",
                "10.10.10.10",
                "m1",
                "10101010",
                "vendor",
                "firmware_version",
                "mgmt_mac",
            )
        ]
        loc_net_code_id_map = {"lvs1": 1}
        model_pid_id_map = {"m": 1, "m1": 2}
        fake_now = "2020-01-01 00:00:10+00:00"
        with freeze_time(fake_now):
            update_ap_device_handler(update_dev, loc_net_code_id_map, model_pid_id_map)
        dev_qs = Device.objects.filter(name="pvg0-ccc")
        self.assertEqual(1, dev_qs.count())
        dev = dev_qs.first()
        self.assertEqual("pvg0-ccc", dev.name)
        self.assertEqual(1, dev.location_id)
        self.assertEqual("prod", dev.status)

    def test_invalidate_update_ap_device_handler(self):
        # unique for name and status
        ap_or_controller = namedtuple(
            "ap_or_controller",
            [
                "location",
                "dev_class",
                "name",
                "mgmt_ip",
                "model",
                "serial_number",
                "vendor",
                "firmware_version",
                "mgmt_mac",
            ],
        )
        update_dev = [
            ap_or_controller(
                "lvs1", "Aruba LWAP", "pvg0-xx0", "8.8.8.8", "m3", "8888", "vendor", "firmware_version", "mgmt_mac"
            )
        ]
        loc_net_code_id_map = {"lvs1": 1}
        model_pid_id_map = {"m": 1, "m1": 2}
        update_ap_device_handler(update_dev, loc_net_code_id_map, model_pid_id_map)
        dev_qs = Device.objects.filter(name="pvg0-xx0", status=Device.DECOM)
        self.assertEqual(1, dev_qs.count())
        dev = dev_qs.first()
        self.assertEqual("pvg0-xx0", dev.name)
        self.assertEqual("8888", dev.serial_number)
        self.assertEqual("8.8.8.8", dev.mgmt_ip)

    @patch(
        "utils.aruba_api.get_cookies_from_session",
        return_value=[{"name": "n", "value": "v", "path": "p", "domain": "d", "expires": 0}],
    )
    def test_fetch_ap_list(self, mock_get_cookies_from_session):

        with responses.RequestsMock() as rsps:
            uri = "credential_0={0}&credential_1={1}&destination=/&login=Log%20In".format(
                settings.AIRWAVE_USER.lower(), settings.AIRWAVE_PASSWD.lower()
            )
            rsps.add(
                responses.POST,
                f"https://{uri}/LOGIN",
                body="{}",
                status=200,
                content_type="application/x-www-form-urlencoded",
            )
            body = self.response_body
            rsps.add(
                responses.GET,
                f"https://{uri}/ap_list.xml",
                body=body,
                status=200,
                content_type="application/x-www-form-urlencoded",
            )

            ap_and_controller_list = fetch_ap_list(uri)
            mock_get_cookies_from_session.assert_called_once()
            dev = ap_and_controller_list[0]
            self.assertEqual("Aruba LWAP", dev.dev_class)
            self.assertEqual("8.6.0.8", dev.firmware_version)
            self.assertEqual("dbl1", dev.location)
            self.assertEqual("10.238.15.199", dev.mgmt_ip)
            self.assertEqual("44:48:C1:C4:AF:0C", dev.mgmt_mac)
            self.assertEqual("AP 225", dev.model)
            self.assertEqual("dbl1-1-01", dev.name)
            self.assertEqual("CND2HMV3M7", dev.serial_number)
            self.assertEqual("Aruba", dev.vendor)

    @patch(
        "utils.aruba_api.get_cookies_from_session",
        return_value=[{"name": "n", "value": "v", "path": "p", "domain": "d", "expires": 0}],
    )
    def test_fetch_ap_list_with_exception_response(self, mock_get_cookies_from_session):

        with responses.RequestsMock() as rsps:
            uri = "credential_0={0}&credential_1={1}&destination=/&login=Log%20In".format(
                settings.AIRWAVE_USER.lower(), settings.AIRWAVE_PASSWD.lower()
            )
            rsps.add(
                responses.POST,
                f"https://{uri}/LOGIN",
                body="{}",
                status=200,
                content_type="application/x-www-form-urlencoded",
            )
            body = self.response_body
            rsps.add(
                responses.GET,
                f"https://{uri}/ap_list.xml",
                body=body,
                status=500,
                content_type="application/x-www-form-urlencoded",
            )
            rsps.add(
                responses.GET,
                f"https://{uri}/ap_list.xml",
                body=body,
                status=500,
                content_type="application/x-www-form-urlencoded",
            )
            try:
                fetch_ap_list(uri)
            except Exception as e:
                self.assertEqual(RegionCanNotReach, type(e))
            self.assertEqual(2, mock_get_cookies_from_session.call_count)

    def test_filter_hostname_invalid_ap(self):
        ap_list = [
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx1", "1.1.1.1", "m", "2222", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "44:48:c1:c0:19:54", "2.2.2.2", "m", "3333", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "LAB1-2", "3.3.3.3", "m", "4444", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx4", "4.4.4.4", "m", "5555", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx5", "5.5.5.5", "m", "6666", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lab1-corp-wl01", "6.6.6.6", "m", "7777", "vendor1", "version_1", "xxx"
            ),
        ]
        filtered_ap_list = _filter_hostname_invalid_ap(ap_list)
        self.assertEqual(3, len(filtered_ap_list))
        self.assertEqual("lvs1-xx1", filtered_ap_list[0].name)
        self.assertEqual("lvs1-xx4", filtered_ap_list[1].name)
        self.assertEqual("lvs1-xx5", filtered_ap_list[2].name)

    @patch("network.tasks.sync_ap_task.logger")
    def test_filter_no_net_code_ap(self, mock_logger):
        ap_list = [
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx1", "1.1.1.1", "m", "2222", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "44:48:c1:c0:19:54", "2.2.2.2", "m", "3333", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "LAB1-2", "3.3.3.3", "m", "4444", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx4", "4.4.4.4", "m", "5555", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs1", "Aruba LWAP", "lvs1-xx5", "5.5.5.5", "m", "6666", "vendor1", "version_1", "xxx"
            ),
            self.ap_or_controller(
                "lvs2", "Aruba LWAP", "lab1-corp-wl01", "6.6.6.6", "m", "7777", "vendor1", "version_1", "xxx"
            ),
        ]
        loc_net_code_id_map = {"lvs1": 1}
        filtered_ap_list = _filter_no_net_code_ap(ap_list, loc_net_code_id_map)
        self.assertEqual(5, len(filtered_ap_list))
        log_msg = (
            f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} These locations are not exist in lighthouse, "
            f"so the device under these locations won't add in lighthouse: {set(['lvs2'])}"
        )
        mock_logger.info.assert_called_once_with(log_msg)

    @responses.activate
    @patch("utils.aruba_api.get_session", return_value=requests.Session())
    def test_fetch_ap_list_when_info_missed(self, mock_session):
        uri = "https://test/ap_list.xml"
        body = """<?xml version="1.0" encoding="utf-8" standalone="yes"?>
<amp:amp_ap_list version="1" xmlns:amp="http://www.airwave.com" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" xsi:schemaLocation="http://www.airwave.com amp_ap_list.xsd">
    <ap id="7968">
        <client_count>14</client_count>
        <controller_id>7542</controller_id>
        <device_category>thin_ap</device_category>
        <firmware>8.10.0.5</firmware>
        <lan_ip>10.249.221.174</lan_ip>
        <lan_mac>1C:28:AF:CA:1C:88</lan_mac>
        <mfgr>Aruba</mfgr>
        <model id="799">AP 535</model>
        <name>pvg5-2-7</name>
        <serial_number>VNLZK9W30K</serial_number>
    </ap>
    <ap id="7968">
        <client_count>14</client_count>
        <controller_id>7542</controller_id>
        <device_category>thin_ap</device_category>
        <firmware>8.10.0.5</firmware>
        <lan_ip>10.249.221.174</lan_ip>
        <lan_mac>1C:28:AF:CA:1C:88</lan_mac>
        <mfgr>Aruba</mfgr>
        <model id="799">AP 535</model>
        <name>pvg5-2-7</name>
    </ap>
</amp:amp_ap_list>"""
        responses.add_passthru("https://test/LOGIN")
        responses.add(
            responses.GET,
            uri,
            body=body,
            status=200,
            content_type="application/json",
        )

        ap_and_controller_list = fetch_ap_list("test")
        mock_session.assert_called_once_with("test")
        self.assertEqual(1, len(ap_and_controller_list))

    @patch("network.tasks.sync_ap_task.logger")
    def test_get_first_unique_ap_device(self, mock_logger):
        dev = get_first_unique_ap_device("9999")
        self.assertEqual(0, mock_logger.info.call_count)
        self.assertNotEqual(dev, None)
        self.assertEqual(dev.serial_number, "9999")

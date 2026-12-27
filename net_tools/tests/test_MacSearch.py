import datetime
import json
import os

from django.conf import settings
from django.test import TestCase, override_settings
from django.utils import timezone
from freezegun import freeze_time

import lighthouse.const
from net_tools.models import EndPointInfo, InterfaceBase


@override_settings(MAC_LEN_LIMIT=2)
class SearchTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # create interface
        cls.baseurl = f"/{lighthouse.const.PROJECT_NAME}/api/v1/net_tools/endpoint_info/"
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_SearchTest.json")).read())
        interfaces = data["interface_bases"]
        cls.interface0 = InterfaceBase.objects.create(**interfaces[0])
        cls.interface1 = InterfaceBase.objects.create(**interfaces[1])
        cls.interface2 = InterfaceBase.objects.create(**interfaces[2])
        cls.interface3 = InterfaceBase.objects.create(**interfaces[3])

        cls.fake_now = "2020-01-01T00:00:20Z"
        with freeze_time(cls.fake_now):
            endpoints = data["endpoints"]
            cls.endpoint0 = EndPointInfo.objects.create(**endpoints[0], last_sync_time=timezone.now())
            cls.endpoint1 = EndPointInfo.objects.create(**endpoints[1], last_sync_time=timezone.now())
            cls.endpoint2 = EndPointInfo.objects.create(**endpoints[2], last_sync_time=timezone.now())
            cls.endpoint3 = EndPointInfo.objects.create(**endpoints[3], last_sync_time=timezone.now())
            cls.endpoint3 = EndPointInfo.objects.create(**endpoints[4], last_sync_time=timezone.now())

    def test_search_mac(self):
        resp = self.client.get(f"{self.baseurl}?mac_addr__in=00:00:00:00:00:00")
        results = resp.data["results"]
        self.assertEqual(1, len(results))
        result = results[0]
        self.assertEqual("host0", result["device_name"])
        self.assertEqual("e0/0", result["interface_name"])
        self.assertEqual("TRUNK123", result["description"])
        self.assertEqual("21", result["vlan"])
        self.assertEqual("11.11.11.11", result["ip_addr"])
        self.assertEqual("00:00:00:00:00:00", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(False, result["is_expired"])

    def test_search_macs(self):
        resp = self.client.get(f"{self.baseurl}?mac_addr__in=00:00:00:00:00:00," f"01:01:01:01:01:01")
        results = resp.data["results"]
        self.assertEqual(2, len(results))
        result = results[0]
        self.assertEqual("host0", result["device_name"])
        self.assertEqual("e0/0", result["interface_name"])
        self.assertEqual("TRUNK123", result["description"])
        self.assertEqual("21", result["vlan"])
        self.assertEqual("11.11.11.11", result["ip_addr"])
        self.assertEqual("00:00:00:00:00:00", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        result = results[1]
        self.assertEqual("host1", result["device_name"])
        self.assertEqual("e0/1", result["interface_name"])
        self.assertEqual("TRUNK456", result["description"])
        self.assertEqual("22", result["vlan"])
        self.assertEqual("12.12.12.12", result["ip_addr"])
        self.assertEqual("01:01:01:01:01:01", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(False, result["is_expired"])

    def test_search_macs2(self):
        resp = self.client.get(
            f"{self.baseurl}?mac_addr__in=00:00:00:00:00:00," f"01:01:01:01:01:01," f"02:02:02:02:02:02"
        )
        results = resp.data["detail"]
        self.assertEqual("This operation is risky and can a small number of inquiries", results)

    def test_search_is_expired(self):
        resp = self.client.get(f"{self.baseurl}?mac_addr__in=02:02:02:02:02:02&" f"is_expired=True")
        results = resp.data["results"]
        self.assertEqual(1, len(results))
        result = results[0]
        self.assertEqual("host2", result["device_name"])
        self.assertEqual("e0/2", result["interface_name"])
        self.assertEqual("TRUNK789", result["description"])
        self.assertEqual("23", result["vlan"])
        self.assertEqual("13.13.13.13", result["ip_addr"])
        self.assertEqual("02:02:02:02:02:02", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(True, result["is_expired"])

    def test_search_ip(self):
        resp = self.client.get(f"{self.baseurl}?mac_addr__in=00:00:00:00:00:00&" f"ip_addr__in=11.11.11.11")
        results = resp.data["results"]
        self.assertEqual(1, len(results))
        result = results[0]
        self.assertEqual(self.endpoint0.id, result["id"])
        self.assertEqual("host0", result["device_name"])
        self.assertEqual("e0/0", result["interface_name"])
        self.assertEqual("TRUNK123", result["description"])
        self.assertEqual("21", result["vlan"])
        self.assertEqual("11.11.11.11", result["ip_addr"])
        self.assertEqual("00:00:00:00:00:00", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(False, result["is_expired"])

    def test_search_ips(self):
        resp = self.client.get(
            f"{self.baseurl}?mac_addr__in=00:00:00:00:00:00,"
            f"01:01:01:01:01:01&"
            f"ip_addr__in=11.11.11.11,"
            f"12.12.12.12"
        )
        results = resp.data["results"]
        self.assertEqual(2, len(results))
        result = results[0]
        self.assertEqual(self.endpoint0.id, result["id"])
        self.assertEqual("host0", result["device_name"])
        self.assertEqual("e0/0", result["interface_name"])
        self.assertEqual("TRUNK123", result["description"])
        self.assertEqual("21", result["vlan"])
        self.assertEqual("11.11.11.11", result["ip_addr"])
        self.assertEqual("00:00:00:00:00:00", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(False, result["is_expired"])
        result = results[1]
        self.assertEqual(self.endpoint1.id, result["id"])
        self.assertEqual("host1", result["device_name"])
        self.assertEqual("e0/1", result["interface_name"])
        self.assertEqual("TRUNK456", result["description"])
        self.assertEqual("22", result["vlan"])
        self.assertEqual("12.12.12.12", result["ip_addr"])
        self.assertEqual("01:01:01:01:01:01", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(False, result["is_expired"])

    def test_search_is_not_trunk(self):
        resp = self.client.get(f"{self.baseurl}?mac_addr__in=03:03:03:03:03:03&" f"is_not_trunk=true")
        results = resp.data["results"]
        self.assertEqual(1, len(results))
        result = results[0]
        self.assertEqual("host3", result["device_name"])
        self.assertEqual("e0/3", result["interface_name"])
        self.assertEqual("100", result["description"])
        self.assertEqual("24", result["vlan"])
        self.assertEqual("14.14.14.14", result["ip_addr"])
        self.assertEqual("03:03:03:03:03:03", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(True, result["is_expired"])

    def test_search_is_not_trunk_mac(self):
        resp = self.client.get(f"{self.baseurl}?is_not_trunk=true")
        results = resp.data["detail"]
        self.assertEqual("mac_addr can not be empty", results)

    def test_search_is_not_trunk_mac2(self):
        resp = self.client.get(f"{self.baseurl}?is_not_trunk=true&" f"mac_addr__in=00:00:00:00:00:00")
        results = resp.data["results"]
        self.assertEqual(0, len(results))

    def test_search_is_not_trunk_mac3(self):
        resp = self.client.get(f"{self.baseurl}?is_not_trunk=true&" f"mac_addr__in=03:03:03:03:03:03")
        results = resp.data["results"]
        self.assertEqual(1, len(results))
        result = results[0]
        self.assertEqual("host3", result["device_name"])
        self.assertEqual("e0/3", result["interface_name"])
        self.assertEqual("100", result["description"])
        self.assertEqual("24", result["vlan"])
        self.assertEqual("14.14.14.14", result["ip_addr"])
        self.assertEqual("03:03:03:03:03:03", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(True, result["is_expired"])

    def test_search_is_not_trunk_mac4(self):
        resp = self.client.get(f"{self.baseurl}?is_not_trunk=true&" f"mac_addr__in=04:04:04:04:04:04")
        results = resp.data["results"]
        self.assertEqual(1, len(results))
        result = results[0]
        self.assertEqual("host4", result["device_name"])
        self.assertEqual("e0/4", result["interface_name"])
        self.assertEqual("", result["description"])
        self.assertEqual("25", result["vlan"])
        self.assertEqual("15.15.15.15", result["ip_addr"])
        self.assertEqual("04:04:04:04:04:04", result["mac_addr"])
        self.assertEqual(self.fake_now, result["last_sync_time"])
        self.assertEqual(False, result["is_expired"])

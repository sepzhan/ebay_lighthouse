import json
import os
import socket
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from net_tools.consumer import ArpTableConsumer
from net_tools.models import EndPointInfo, EndpointOwner, InterfaceBase
from network.models import Device


class ArpTableConsumerTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_ArpTableConsumerTest.json")).read())

        cls.fake_now = "2020-01-01T00:00:20Z"
        with freeze_time(cls.fake_now):
            devices = data["devices"]
            cls.device0 = Device.objects.create(**devices[0])
            cls.device1 = Device.objects.create(**devices[1])
            cls.device2 = Device.objects.create(**devices[2])
            interfaces = data["interface_bases"]
            cls.interface0 = InterfaceBase.objects.create(**interfaces[0])
            cls.interface1 = InterfaceBase.objects.create(**interfaces[1])
            cls.interface2 = InterfaceBase.objects.create(**interfaces[2])
            cls.interface3 = InterfaceBase.objects.create(**interfaces[3])
            endpoints = data["endpoints"]
            cls.endpoint0 = EndPointInfo.objects.create(**endpoints[0], last_sync_time=timezone.now())
            cls.endpoint1 = EndPointInfo.objects.create(**endpoints[1], last_sync_time=timezone.now())
            cls.endpoint2 = EndPointInfo.objects.create(**endpoints[2], last_sync_time=timezone.now())
            cls.endpoint3 = EndPointInfo.objects.create(**endpoints[3], last_sync_time=timezone.now())
            endpoint_owners = data["endpoint_owners"]
            cls.endpoint0 = EndpointOwner.objects.create(**endpoint_owners[0], last_sync_time=timezone.now())
            cls.endpoint1 = EndpointOwner.objects.create(**endpoint_owners[1], last_sync_time=timezone.now())

    @patch("socket.gethostbyaddr", side_effect=[["endpoint_name0"], ["endpoint_name1"], socket.herror])
    @patch(
        "utils.smart_it.SmartItHandler.get_endpoint_info",
        return_value=[
            {"Name": "endpoint_name0", "Owner_contact": "owner0", "Primary Capability": "Switch"},
            {"Name": "endpoint_name1", "Owner_contact": None, "Primary Capability": "Switch"},
        ],
    )
    @patch(
        "net_tools.consumer.ArpTableConsumer._get_info_from_legacy_table",
        return_value=[
            {
                "endpoint_mac": "1A:1A:1A:1A:1A:1A",
                "endpoint_ip": "111.111.111.111",
                "endpoint_name": "endpoint_name0",
                "endpoint_owner": "owner0",
                "endpoint_type": "Switch",
                "platform": "SmartIT",
            },
            {
                "endpoint_mac": "1C:1C:1C:1C:1C:1C",
                "endpoint_ip": "133.133.133.133",
                "endpoint_name": "Unknown",
                "endpoint_owner": "Unknown",
                "endpoint_type": "vlan_name2",
                "platform": "IPAM",
            },
            {
                "endpoint_mac": "1B:1B:1B:1B:1B:1B",
                "endpoint_ip": "122.122.122.122",
                "endpoint_name": "endpoint_name1",
                "endpoint_owner": "owner1",
                "endpoint_type": "Server",
                "platform": "LegacyTable",
            },
        ],
    )
    @patch("utils.ipam_api.IpamHandler.get_vlan_name", side_effect=["vlan_name2"])
    def test_handler(self, mock_ipam, mock_legacy_table, mock_smartit, mock_socket):
        arp_table = [
            {"mac": "1A:1A:1A:1A:1A:1A", "ip": "111.111.111.111"},
            {"mac": "1B:1B:1B:1B:1B:1B", "ip": "122.122.122.122"},
            {"mac": "1C:1C:1C:1C:1C:1C", "ip": "133.133.133.133"},
        ]
        fake_now = "2020-01-02T00:00:20Z"
        with freeze_time(fake_now):
            ArpTableConsumer._handler(ArpTableConsumer(), arp_table)

        self.assertEqual(
            True,
            EndpointOwner.objects.filter(
                device_name="host0",
                switch_port="e0/0",
                port_description="xxxx",
                port_status=True,
                endpoint_name="endpoint_name0",
                endpoint_mac="1A:1A:1A:1A:1A:1A",
                endpoint_ip="111.111.111.111",
                endpoint_owner="owner0",
                endpoint_type="Switch",
                platform=EndpointOwner.SMARTIT,
            ).exists(),
        )
        end_owner1 = EndpointOwner.objects.filter(
            device_name="host0",
            switch_port="e0/0",
            port_description="xxxx",
            port_status=True,
            endpoint_name="endpoint_name0",
            endpoint_mac="1A:1A:1A:1A:1A:1A",
            endpoint_ip="111.111.111.111",
            endpoint_owner="owner0",
            endpoint_type="Switch",
            platform=EndpointOwner.SMARTIT,
        ).first()
        self.assertEqual("2020-01-02 00:00:20+00:00", str(end_owner1.last_sync_time))

        self.assertEqual(
            True,
            EndpointOwner.objects.filter(
                device_name="host1",
                switch_port="e0/2",
                port_description="zzzz",
                port_status=True,
                endpoint_name="endpoint_name0",
                endpoint_mac="1A:1A:1A:1A:1A:1A",
                endpoint_ip="111.111.111.111",
                endpoint_owner="owner0",
                endpoint_type="Switch",
                platform=EndpointOwner.SMARTIT,
            ).exists(),
        )

        self.assertEqual(
            True,
            EndpointOwner.objects.filter(
                device_name="host1",
                switch_port="e0/1",
                port_description="yyyy",
                port_status=True,
                endpoint_name="endpoint_name1",
                endpoint_mac="1B:1B:1B:1B:1B:1B",
                endpoint_ip="122.122.122.122",
                endpoint_owner="owner1",
                endpoint_type="Server",
                platform=EndpointOwner.LEGACYTABLE,
            ).exists(),
        )

        self.assertEqual(
            True,
            EndpointOwner.objects.filter(
                device_name="host2",
                switch_port="e0/0",
                port_description="zzzz",
                port_status=True,
                endpoint_name="Unknown",
                endpoint_mac="1C:1C:1C:1C:1C:1C",
                endpoint_ip="133.133.133.133",
                endpoint_owner="Unknown",
                endpoint_type="vlan_name2",
                platform=EndpointOwner.IPAM,
            ).exists(),
        )

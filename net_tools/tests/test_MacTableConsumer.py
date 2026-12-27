# coding:utf-8
__author__ = 'cwang14'

import json
import os

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from net_tools.consumer import MacTableConsumer
from net_tools.models import InterfaceBase, EndPointInfo


class MacTableConsumerTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        data = json.loads(
            open(os.path.join(base_dir, 'data_MacTableConsumerTest.json')).read())

        cls.fake_now = '2020-01-01T00:00:20Z'
        with freeze_time(cls.fake_now):
            interfaces = data['interface_bases']
            cls.interface0 = InterfaceBase.objects.create(**interfaces[0])
            cls.interface1 = InterfaceBase.objects.create(**interfaces[1])
            endpoints = data['endpoints']
            cls.endpoint0 = EndPointInfo.objects.create(**endpoints[0],
                                                        last_sync_time=timezone.now())
            cls.endpoint1 = EndPointInfo.objects.create(**endpoints[1],
                                                        last_sync_time=timezone.now())

    def test_handler(self):
        mac_info = {'dev_name': 'host0', "update_flag": 1,
                    'macs': [
                        {'mac': 'XXXX', 'ip': None, 'vlan': '160',
                         'port': 'e0/0', 'description': 'xxxx'},
                        {'mac': 'ZZZZ', 'ip': None, 'vlan': '10',
                         'port': 'e0/1', 'description': 'zzzz'}]}
        fake_now = '2020-01-02T00:00:20Z'
        with freeze_time(fake_now):
            MacTableConsumer._handler(mac_info)
        self.assertEqual(True, EndPointInfo.objects.filter(device_name='host0',
                                                           interface_name='e0/0',
                                                           mac_addr='XXXX').exists())
        intf_1 = EndPointInfo.objects.filter(device_name='host0',
                                             interface_name='e0/0',
                                             mac_addr='XXXX').first()
        self.assertEqual(False, intf_1.is_expired)
        self.assertEqual('2020-01-02 00:00:20+00:00', str(intf_1.last_sync_time))

        self.assertEqual(True, EndPointInfo.objects.filter(device_name='host0',
                                                           interface_name='e0/1',
                                                           mac_addr='ZZZZ').exists())
        intf_2 = EndPointInfo.objects.filter(device_name='host0',
                                             interface_name='e0/1',
                                             mac_addr='ZZZZ').first()
        self.assertEqual(False, intf_2.is_expired)
        self.assertEqual('2020-01-02 00:00:20+00:00', str(intf_2.last_sync_time))

        self.assertEqual(True, EndPointInfo.objects.filter(device_name='host0',
                                                           interface_name='e0/1',
                                                           mac_addr='YYYY').exists())
        intf_3 = EndPointInfo.objects.filter(device_name='host0',
                                             interface_name='e0/1',
                                             mac_addr='YYYY').first()
        self.assertEqual(True, intf_3.is_expired)
        self.assertEqual('2020-01-01 00:00:20+00:00', str(intf_3.last_sync_time))

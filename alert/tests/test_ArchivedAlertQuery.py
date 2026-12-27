# coding:utf-8
__author__ = 'xizhan'

import datetime
import json

from django.test import TestCase
from django.utils import timezone

from alert.models import Event, Alert
from ..tasks import archive_events


class ArchivedAlertListTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        events = cls.events = [
            {
                "id": 1,
                "network_code": "networkcodexxx1",
                "hostname": "host0",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_1",
                "first_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 6)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 6)),
                "alerts": [2],
                "severity": Event.WARNING,
                "message": "message1",
                "extra": "extra",
                "recovered": Event.RECOVERED,
                "last_operator": "jim",
                "operation_status": Event.RESOLVED,
                "operation_history": [{"1": "1"}],
            },
            {
                "id": 2,
                "network_code": "networkcodexxx2",
                "hostname": "host1",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_2",
                "first_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 7)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 7)),
                "alerts": [1],
                "severity": Event.MINOR,
                "message": "message2",
                "extra": "extra",
                "recovered": Event.NOT_RECOVERED,
                "last_operator": "sam",
                "operation_status": Event.RESOLVED,
                "operation_history": [{"1": "1"}]
            },
        ]
        alerts = cls.alerts = [
            {
                "id": 1,
                "time": '2021-11-13T14:41:58.713424Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "event_id": 1
            },
            {
                "id": 2,
                "time": '2021-11-12T14:26:59.438312Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "event_id": 1
            },

            {
                "id": 3,
                "time": '2021-11-12T09:57:02.111993Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "event_id": 2
            },
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.alert0 = Alert.objects.create(**alerts[0])
        cls.alert1 = Alert.objects.create(**alerts[1])
        cls.alert2 = Alert.objects.create(**alerts[2])
        cls.base_url1 = '/lighthouse/api/v1/alert/archived_event/%s/alert/' % cls.event0.id
        cls.base_url2 = '/lighthouse/api/v1/alert/archived_event/%s/alert/' % cls.event1.id

    def test_get_alert_by_event_id(self):
        archive_events()
        truth1 = [
            {
                "time": '2021-11-13T14:41:58.713424Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
            },
            {
                "time": '2021-11-12T14:26:59.438312Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
            }
        ]
        response = self.client.get(self.base_url1)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body['count'], 2)
        result = [r for r in body['results']]
        print(json.dumps(result))
        for k, v in truth1[0].items():
            self.assertEqual(v, result[0][k], msg=k)
        for k, v in truth1[1].items():
            self.assertEqual(v, result[1][k], msg=k)

# coding:utf-8
__author__ = 'xizhan'

import datetime

from django.test import TestCase
from django.utils import timezone

from ..models import Event, ArchivedEvent, ArchivedAlert
from ..tasks import archive_events, clean_expire_data_for_lighthouse_history


class CleanArchivedEventTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        events = [
            {
                "id": 1,
                "network_code": "1",
                "hostname": "host0",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_1",
                "first_alert_time": timezone.make_aware(datetime.datetime(2019, 2, 6)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2019, 2, 6)),
                "alerts": [1],
                "severity": Event.WARNING,
                "message": "message1",
                "extra": "extra",
                "recovered": Event.RECOVERED,
                "last_operator": "jim",
                "operation_status": Event.CLOSED,
                "operation_history": [{"1": "1"}]
            },
            {
                "id": 2,
                "network_code": "1",
                "hostname": "host1",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_2",
                "first_alert_time": timezone.make_aware(datetime.datetime(2022, 2, 6)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2022, 2, 6)),
                "alerts": [1],
                "severity": Event.MINOR,
                "message": "message2",
                "extra": "extra",
                "recovered": Event.NOT_RECOVERED,
                "last_operator": "sam",
                "operation_status": Event.RESOLVED,
                "operation_history": [{"1": "1"}]
            },
            {
                "id": 3,
                "network_code": "1",
                "hostname": "host1",
                "device_status": "prod",
                "console": "netops",
                "alert_source": "zabbix",
                "brief": "brief_3",
                "first_alert_time": timezone.now(),
                "last_alert_time": timezone.now(),
                "alerts": [1],
                "severity": Event.CRITICAL,
                "message": "message3",
                "extra": "extra",
                "recovered": Event.NO_FURTHER_LOG,
                "last_operator": "ryan",
                "operation_status": Event.TROUBLESHOOTING,
                "operation_history": [{"1": "1"}]}
        ]
        alerts = [
            {
                "id": 1,
                "time": '2019-1-13T14:41:58.713424Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "event_id": 1
            },
            {
                "id": 2,
                "time": '2020-1-12T14:26:59.438312Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "event_id": 1
            },

            {
                "id": 3,
                "time": '2020-1-12T09:57:02.111993Z',
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "event_id": 2
            },
        ]
        for e in events:
            Event.objects.create(**e)
        for a in alerts:
            ArchivedAlert.objects.create(**a)

    def test_clean_3Y_data(self):
        archive_events()  # before clean data
        self.assertEqual(2, ArchivedEvent.objects.count())
        self.assertEqual(3, ArchivedAlert.objects.count())
        self.assertEqual(1, Event.objects.count())

        clean_expire_data_for_lighthouse_history()  # after clean data
        self.assertEqual(1, ArchivedEvent.objects.count())
        self.assertEqual(1, ArchivedAlert.objects.count())

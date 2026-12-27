# coding:utf-8
__author__ = "xizhan"

import datetime
import json

from django.test import TestCase
from django.utils import timezone

from alert.models import Event, Note

from ..tasks import archive_events


class ArchivedNoteListTestCase(TestCase):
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
                "operation_history": [{"1": "1"}],
            },
        ]
        notes = cls.notes = [
            {
                "id": 1,
                "content": "Request Failed: 401",
                "user": "xizhan1",
                "event_id": 1,
                "is_root_cause": False,
                "root_cause_type": "Incident",
                "cr_number": "xx",
                "cr_coordinator": "xxx@ebay.com",
            },
            {
                "id": 2,
                "content": "Request Failed: 402",
                "user": "xizhan2",
                "event_id": 1,
                "is_root_cause": True,
                "root_cause_type": "Forgot to set maintain",
                "cr_number": "xx",
                "cr_coordinator": "xxx@ebay.com",
            },
            {
                "id": 3,
                "content": "Request Failed: 403",
                "user": "xizhan3",
                "event_id": 2,
                "is_root_cause": True,
                "root_cause_type": "Forgot to set maintain",
                "cr_number": "xx",
                "cr_coordinator": "xxx@ebay.com",
            },
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.note0 = Note.objects.create(**notes[0])
        cls.note1 = Note.objects.create(**notes[1])
        cls.note2 = Note.objects.create(**notes[2])
        cls.base_url1 = "/lighthouse/api/v1/alert/archived_event/%s/note/" % cls.event0.id

    def test_get_note_by_event_id(self):
        archive_events()
        truth1 = [
            {
                "content": "Request Failed: 402",
                "user": "xizhan2",
                "event": 1,
                "is_root_cause": True,
                "root_cause_type": "Forgot to set maintain",
                "cr_number": "xx",
                "cr_coordinator": "xxx@ebay.com",
            },
            {
                "content": "Request Failed: 401",
                "user": "xizhan1",
                "event": 1,
                "is_root_cause": False,
                "root_cause_type": "Incident",
                "cr_number": "xx",
                "cr_coordinator": "xxx@ebay.com",
            },
        ]
        response = self.client.get(self.base_url1)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], 2)
        result = [r for r in body["results"]]
        print(json.dumps(result))
        for k, v in truth1[0].items():
            self.assertEqual(v, result[0][k], msg=k)
        for k, v in truth1[1].items():
            self.assertEqual(v, result[1][k], msg=k)

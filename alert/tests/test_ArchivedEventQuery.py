# coding:utf-8
__author__ = 'xizhan'

import datetime
import json
import os

from django.test import TestCase, override_settings
from django.utils import timezone
from drf_extension.tool import filter_test_helper, sorter_test_helper
from alert.models import Event, EventTag, Note
from alert.tasks import archive_events


class AlertEventListTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = '/lighthouse/api/v1/alert/archived_event/'
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(
            open(os.path.join(
                base_dir, 'data_ArchivedEventQuery.json')).read())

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
            {
                "id": 3,
                "network_code": "networkcodexxx2",
                "hostname": "host1",
                "device_status": "prod",
                "console": "netops",
                "alert_source": "zabbix",
                "brief": "brief_3",
                "first_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 8)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 8)),
                "alerts": [1],
                "severity": Event.CRITICAL,
                "message": "message3",
                "extra": "extra",
                "recovered": Event.NO_FURTHER_LOG,
                "last_operator": "ryan",
                "operation_status": Event.TROUBLESHOOTING,
                "operation_history": [{"1": "1"}]
            },
        ]
        notes = cls.notes = [
            {
                "id": 1,
                "content": 'test content 1',
                "user": "xizhan1",
                "event_id": 1,
                "is_root_cause": True
            },
            {
                "id": 2,
                "content": 'test1 content 2',
                "user": "xizhan2",
                "event_id": 1,
                "is_root_cause": False
            },

            {
                "id": 3,
                "content": 'test1 content 3',
                "user": "xizhan3",
                "event_id": 2,
                "is_root_cause": False
            },
            {
                "id": 4,
                "content": 'test content 3',
                "user": "xizhan3",
                "event_id": 3,
                "is_root_cause": False
            },
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.event2 = Event.objects.create(**events[2])
        cls.note0 = Note.objects.create(**notes[0])
        cls.note1 = Note.objects.create(**notes[1])
        cls.note2 = Note.objects.create(**notes[2])
        cls.note3 = Note.objects.create(**notes[3])
        cls.tag1 = EventTag.objects.create(id=1, name='netsec_console')
        cls.tag2 = EventTag.objects.create(id=2, name='trap')
        cls.event0.tags.add(cls.tag1)
        cls.event1.tags.add(cls.tag1, cls.tag2)

    def test_general(self):
        archive_events()
        truth = {
            "id": 1,
            "network_code": "networkcodexxx1",
            "hostname": "host0",
            "device_status": "prod",
            "console": "netsec_console",
            "alert_source": "zabbix",
            "brief": "brief_1",
            "extra": "extra",
            "first_alert_time": "2020-02-06T00:00:00Z",
            "last_alert_time": "2020-02-06T00:00:00Z",
            "alert_count": 1,
            "severity": "warning",
            "recovered": "yes",
            "message": "message1",
            "operation_status": "closed",
            "flow_result_status": "no_result",
            "last_operator": "jim",
            "operation_history": [
                {
                    "1": "1"
                }
            ],
            "latest_note": "test1 content 2",
            "is_root_cause": True,
            "note_count": 2,
            "ack_time_cost": 0,
            "respond_time_cost": 0,
            "troubleshooting_time_cost": 0,
            "rcd_time_cost": 0,
            "self_healing_time_cost": 0,
            "incident_ticket_no": ""
        }
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body['count'], 2)
        result = [r for r in body['results'] if r['id'] == 1][0]
        for k, v in truth.items():
            self.assertEqual(v, result[k], msg=k)

    def test_filter(self):
        archive_events()
        filter_test_helper(self, self.test_data_set['filter'])

    def test_sorter(self):
        archive_events()
        fields = [
            'id', 'network_code', 'hostname', 'device_status', 'console',
            'alert_source', 'brief', 'extra', 'first_alert_time',
            'last_alert_time', 'severity', 'recovered', 'message',
            'operation_status', 'flow_result_status', 'last_operator',
            'operation_history', 'note', 'ack_time_cost', 'respond_time_cost',
            'troubleshooting_time_cost', 'rcd_time_cost',
            'self_healing_time_cost', 'incident_ticket_no']
        sorter_test_helper(self, fields)

    def test_filter_about_note_content(self):
        archive_events()
        params = {
            'notes__content__contains': '1',
        }
        truth = [
            {
                "id": 2,
                "alert_count": 1,
                "latest_note": "test1 content 3",
                "note_count": 1,
                "is_root_cause": False
            },
            {
                "id": 1,
                "alert_count": 1,
                "latest_note": "test1 content 2",
                "note_count": 2,
                "is_root_cause": True
            },

        ]
        for k, v in params.items():
            resp = self.client.get(self.base_url, data={k: v})
            self.assertEqual(resp.status_code, 200)
            body = resp.data
            self.assertEqual(2, body['count'])
            result = [r for r in body['results']]
            for k, v in truth[0].items():
                self.assertEqual(v, result[0][k], msg=k)

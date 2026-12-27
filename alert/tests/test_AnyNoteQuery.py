import datetime
import json

from django.test import TestCase
from django.utils import timezone

from alert.models import Event, Note


class AnyNoteTestCase(TestCase):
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
                "operation_status": Event.UNACK,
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
                "operation_status": Event.ACKED,
                "operation_history": [{"1": "1"}],
            },
        ]
        notes = cls.notes = [
            {
                "id": 1,
                "content": "test content 1",
                "user": "xizhan1",
                "event_id": 1,
                "is_root_cause": False,
                "cr_number": None,
                "cr_coordinator": None,
                "root_cause_type": "Incident",
            },
            {
                "id": 2,
                "content": "test content 2",
                "user": "xizhan2",
                "event_id": 1,
                "is_root_cause": True,
                "cr_number": "cr0001",
                "cr_coordinator": "xizhan",
                "root_cause_type": "Forgot to set maintain",
            },
            {
                "id": 3,
                "content": "test content 3",
                "user": "xizhan3",
                "event_id": 2,
                "is_root_cause": False,
                "cr_number": None,
                "cr_coordinator": None,
                "root_cause_type": "Incident",
            },
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.note0 = Note.objects.create(**notes[0])
        cls.note1 = Note.objects.create(**notes[1])
        cls.note2 = Note.objects.create(**notes[2])
        cls.base_url_list_and_create = "/lighthouse/api/v1/alert/event/%s/any_note/" % cls.event0.id
        cls.base_url_update_and_destroy = "/lighthouse/api/v1/alert/event/%s/any_note/%s/" % (
            cls.event0.id,
            cls.note0.id,
        )

    def test_get_note_by_event_id(self):
        truth = [
            {
                "content": "test content 2",
                "user": "xizhan2",
                "event": 1,
                "is_root_cause": True,
                "cr_number": "cr0001",
                "cr_coordinator": "xizhan",
                "root_cause_type": "Forgot to set maintain",
            },
            {
                "content": "test content 1",
                "user": "xizhan1",
                "event": 1,
                "is_root_cause": False,
                "cr_number": None,
                "cr_coordinator": None,
                "root_cause_type": "Incident",
            },
        ]
        response = self.client.get(self.base_url_list_and_create)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], 2)
        result = [r for r in body["results"]]
        print(json.dumps(result))
        for k, v in truth[0].items():
            self.assertEqual(v, result[0][k], msg=k)
        for k, v in truth[1].items():
            self.assertEqual(v, result[1][k], msg=k)

    def test_create_note_by_event_id(self):
        truth = {
            "content": "test content 1",
            "user": "xizhan1",
            "event": 1,
            "is_root_cause": True,
            "cr_number": None,
            "cr_coordinator": None,
            "root_cause_type": "Incident",
        }
        data = {
            "content": self.note0.content,
            "is_root_cause": True,
            "cr_number": None,
            "cr_coordinator": None,
            "root_cause_type": "Incident",
        }
        response = self.client.post(
            path=self.base_url_list_and_create,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xizhan1"},
        )
        self.assertEqual(response.status_code, 201)
        body = response.data
        for k, v in truth.items():
            self.assertEqual(v, body[k], msg=k)

    def test_update_note_by_note_id(self):
        truth = {"content": "test content 2", "user": "xizhan1", "event": 1, "is_root_cause": False}
        data = {"content": "test content 2", "is_root_cause": False, "root_cause_type": "Incident"}
        response0 = self.client.patch(
            path=self.base_url_update_and_destroy,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "admin"},
        )
        body0 = response0.data
        self.assertEqual(response0.status_code, 200)
        for k, v in truth.items():
            self.assertEqual(v, body0[k], msg=k)

    def test_destroy_note_by_note_id(self):
        response0 = self.client.delete(path=self.base_url_update_and_destroy, **{"HTTP_USER": "admin"})
        body0 = response0.data
        self.assertEqual(response0.status_code, 204)
        self.assertIsNone(body0)

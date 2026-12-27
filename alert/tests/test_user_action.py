import datetime
import json

from django.test import TestCase, Client
from freezegun import freeze_time

from ..models import Event, Note


class UserActionTestCase(TestCase):
    def setUp(self) -> None:
        self.client = Client(HTTP_User='test')
        alert_time_str = "2020-01-01T00:00:00+00:00"
        alert_time = datetime.datetime.fromisoformat(alert_time_str)
        event = {
            "id": 1, "network_code": "x", "hostname": "host",
            "device_status": "prod", "console": "netsec_console",
            "alert_source": "zabbix", "brief": "1",
            "first_alert_time": alert_time, "last_alert_time": alert_time,
            "alerts": [1],
            "operation_history": [],
            "severity": Event.WARNING,
            "message": "...", "extra": "",
            "recovered": Event.NOT_RECOVERED,
            "operation_status": Event.UNACK}
        note = {
            "id": 1,
            "content": 'test content 1',
            "user": "xizhan1",
            "event_id": 1
        }
        self.event = Event.objects.create(**event)
        self.note = Note.objects.create(**note)
        self.url = '/lighthouse/api/v1/alert/event/%s/' % self.event.id

    def test_operation_overall(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2021-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.ACKED)
        self.assertEqual(len(event.operation_history), 1)
        self.assertEqual(event.operation_history[0]['user'], 'test')
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[0]['time'], fake_now)
        self.assertEqual(event.ack_time_cost, 31622410)

    def test_respond(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")

        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.TROUBLESHOOTING)
        self.assertEqual(len(event.operation_history), 2)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[1]['time'], fake_now)
        self.assertEqual(event.respond_time_cost, 10)

    def test_troubleshooting(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.RCD}
        fake_now = '2020-01-01T00:00:30+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.RCD)
        self.assertEqual(len(event.operation_history), 3)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[2]['operation'], Event.RCD)
        self.assertEqual(event.operation_history[2]['time'], fake_now)
        self.assertEqual(event.troubleshooting_time_cost, 10)

    def test_RCD(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.RCD}
        fake_now = '2020-01-01T00:00:30+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.RESOLVED}
        fake_now = '2020-01-01T00:00:40+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.RESOLVED)
        self.assertEqual(len(event.operation_history), 4)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[2]['operation'], Event.RCD)
        self.assertEqual(event.operation_history[3]['operation'],
                         Event.RESOLVED)
        self.assertEqual(event.operation_history[3]['time'], fake_now)
        self.assertEqual(event.rcd_time_cost, 10)

    def test_unack2troubleshooting(self):
        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.TROUBLESHOOTING)
        self.assertEqual(len(event.operation_history), 2)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[1]['time'], fake_now)
        self.assertEqual(event.respond_time_cost, 0)
        self.assertEqual(event.ack_time_cost, 10)

    def test_RCD2troubleshooting(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.RCD}
        fake_now = '2020-01-01T00:00:30+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:40+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.TROUBLESHOOTING)
        self.assertEqual(len(event.operation_history), 4)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[2]['operation'], Event.RCD)
        self.assertEqual(event.operation_history[3]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[3]['time'], fake_now)
        self.assertEqual(event.rcd_time_cost, 10)

    def test_troubleshooting2resolved(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.TROUBLESHOOTING}
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.RESOLVED}
        fake_now = '2020-01-01T00:00:30+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.RESOLVED)
        self.assertEqual(len(event.operation_history), 3)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.TROUBLESHOOTING)
        self.assertEqual(event.operation_history[2]['operation'],
                         Event.RESOLVED)
        self.assertEqual(event.operation_history[2]['time'], fake_now)
        self.assertEqual(event.troubleshooting_time_cost, 10)

    def test_acked2resolved(self):
        data = {"operation_status": Event.ACKED}
        fake_now = '2020-01-01T00:00:10+00:00'
        with freeze_time(fake_now):
            self.client.patch(self.url, json.dumps(data),
                              content_type="application/json")
        data = {"operation_status": Event.RESOLVED}
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            resp = self.client.patch(self.url, json.dumps(data),
                                     content_type="application/json")
        self.assertEqual(resp.status_code, 200)
        event = Event.objects.first()
        self.assertEqual(event.operation_status, Event.RESOLVED)
        self.assertEqual(len(event.operation_history), 2)
        self.assertEqual(event.operation_history[0]['operation'], Event.ACKED)
        self.assertEqual(event.operation_history[1]['operation'],
                         Event.RESOLVED)
        self.assertEqual(event.operation_history[1]['time'], fake_now)
        self.assertEqual(event.troubleshooting_time_cost, 10)

    def test_latest_note(self):
        truth = {
            "latest_note": 'test content 1'
        }
        self.url = '/lighthouse/api/v1/alert/event/?id=%s' % self.event.id
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        body = resp.data
        result = [r for r in body['results']]
        print(result)
        for k, v in truth.items():
            self.assertEqual(v, result[0][k], msg=k)

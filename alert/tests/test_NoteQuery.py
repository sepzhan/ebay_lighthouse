import datetime
import json
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from alert.models import Event, Note


class NoteTestCase(TestCase):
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
            {"id": 1, "content": "test content 1", "user": "xizhan1", "event_id": 1, "is_root_cause": True},
            {"id": 2, "content": "test content 2", "user": "xizhan2", "event_id": 1, "is_root_cause": False},
            {"id": 3, "content": "test content 3", "user": "xizhan3", "event_id": 2, "is_root_cause": False},
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.note0 = Note.objects.create(**notes[0])
        cls.note1 = Note.objects.create(**notes[1])
        cls.note2 = Note.objects.create(**notes[2])
        cls.base_url_list_and_create = "/lighthouse/api/v1/alert/event/%s/note/" % cls.event0.id
        cls.base_url_bulk_create = "/lighthouse/api/v1/alert/bulk_creation_note/"
        cls.base_url_update_and_destroy = "/lighthouse/api/v1/alert/event/%s/note/%s/" % (cls.event0.id, cls.note0.id)

    def test_get_note_by_event_id(self):
        truth = [
            {"content": "test content 2", "user": "xizhan2", "event": 1, "is_root_cause": False},
            {"content": "test content 1", "user": "xizhan1", "event": 1, "is_root_cause": True},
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
        truth = {"content": "test content 1", "user": "xizhan1", "event": 1, "is_root_cause": False}
        data = {"content": self.note0.content, "is_root_cause": False, "root_cause_type": "Incident"}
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

    @patch("utils.atom_api.AtomHandler._send_email")
    @patch("utils.ldap_api.LDAPHandler.connect", return_value=None)
    @patch("utils.ldap_api.LDAPHandler.verify_user", return_value=True)
    def test_create_note_by_event_id_and_send_email(self, mock_ldap1, mock_ldap2, mock_email):
        truth = {
            "content": "test content 1",
            "user": "xizhan1",
            "event": 1,
            "is_root_cause": True,
            "cr_number": "cr100",
            "cr_coordinator": "xizhan",
            "root_cause_type": "Forgot to set maintain",
        }
        data = {
            "content": self.note0.content,
            "is_root_cause": True,
            "cr_number": "cr100",
            "cr_coordinator": "xizhan",
            "root_cause_type": "Forgot to set maintain",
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
        self.assertEqual(0, mock_email.call_count)
        self.assertEqual(1, mock_ldap1.call_count)
        self.assertEqual(1, mock_ldap2.call_count)

    @patch(
        "utils.atom_api.AtomHandler._get_email_params",
        return_vaule={
            "cr_number": "cr200",
            "event_table_content": f"""
            <tr>
              <th>Hostname</th>
              <th>Brief</th>
              <th>Message</th>
              <th>Event ID</th>
            </tr>
            <tr>
              <td>host0</td>
              <td>brief_1</td>
              <td>message1</td>
              <td>1</td>
            </tr>
            <tr>
              <td>host1</td>
              <td>brief_2</td>
              <td>message2</td>
              <td>2</td>
            </tr>
        """,
        },
    )
    @patch(
        "utils.atom_api.AtomHandler._get_message",
        return_vaule=f"""
    <html>
      <body>
        <p>For cr200, you might forget to set 'Maintain' for the impacted devices and interfaces which has
        triggered the below false alerts. Please go to
        <a href="https://lighthouse.corp.ebay.com/inventory/device/all">Lighthouse</a> to set 'Maintain' for the
        relevant devices or interfaces immediately.</p>
        <p>If any issue, please report to
        <a href="mailto:dl-ebay-GNS-DevTooling@ebay.com">DL-ebay-GNS-DevTooling@ebay.com</a>.</p>
        <table border="1">
           <tr>
              <th>Hostname</th>
              <th>Brief</th>
              <th>Message</th>
              <th>Event ID</th>
            </tr>
            <tr>
              <td>host0</td>
              <td>brief_1</td>
              <td>message1</td>
              <td>1</td>
            </tr>
            <tr>
              <td>host1</td>
              <td>brief_2</td>
              <td>message2</td>
              <td>2</td>
            </tr>
        </table>
      </body>
    </html>
    """,
    )
    @patch("utils.atom_api.AtomHandler._send_email")
    @patch("utils.ldap_api.LDAPHandler.connect", return_value=None)
    @patch("utils.ldap_api.LDAPHandler.verify_user", return_value=True)
    def test_bulk_create_note_and_send_email(
        self, mock_ldap1, mock_ldap2, mock_email, mock_get_message, mock_event_table_content
    ):
        truth = {
            "content": "test content 1",
            "user": "xizhan1",
            "is_root_cause": True,
            "cr_number": "cr200",
            "cr_coordinator": "xizhan",
            "root_cause_type": "Forgot to set maintain",
        }
        data = {
            "event_ids": [1, 2],
            "content": self.note0.content,
            "is_root_cause": True,
            "cr_number": "cr200",
            "cr_coordinator": "xizhan",
            "root_cause_type": "Forgot to set maintain",
        }
        response = self.client.post(
            path=self.base_url_bulk_create,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xizhan1"},
        )
        self.assertEqual(response.status_code, 201)
        body = response.data
        for k, v in truth.items():
            self.assertEqual(v, body[k], msg=k)
        self.assertEqual(0, mock_get_message.call_count)
        self.assertEqual(0, mock_event_table_content.call_count)
        self.assertEqual(0, mock_email.call_count)
        self.assertEqual(1, mock_ldap1.call_count)
        self.assertEqual(1, mock_ldap2.call_count)

    def test_update_note_by_note_id(self):
        truth = {"content": "test content 2", "user": "xizhan1", "event": 1, "is_root_cause": True}
        data = {"content": "test content 2", "is_root_cause": True, "root_cause_type": "Incident"}
        response0 = self.client.patch(
            path=self.base_url_update_and_destroy,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xizhan"},
        )
        self.assertEqual(response0.status_code, 403)  # permission forbidden
        response1 = self.client.patch(
            path=self.base_url_update_and_destroy,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xizhan1"},
        )
        body1 = response1.data
        print(body1)
        self.assertEqual(response1.status_code, 200)
        for k, v in truth.items():
            self.assertEqual(v, body1[k], msg=k)

    def test_destroy_note_by_note_id(self):
        response0 = self.client.delete(path=self.base_url_update_and_destroy, **{"HTTP_USER": "xizhan"})
        self.assertEqual(response0.status_code, 403)  # permission forbidden
        response1 = self.client.delete(path=self.base_url_update_and_destroy, **{"HTTP_USER": "xizhan1"})
        body1 = response1.data
        self.assertEqual(response1.status_code, 204)
        self.assertIsNone(body1)

# coding:utf-8
__author__ = "王臣"

import datetime
import json
import os
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from drf_extension.tool import filter_test_helper, sorter_test_helper
from gns_api.exception import IncidentTicketNumberIsNotCorrect
from requests import HTTPError

from alert.models import Event, EventTag, ExtendEventInfo, Note


class AlertEventListTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = "/lighthouse/api/v1/alert/event/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_EventQuery.json")).read())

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
                "operation_history": [{"1": "1"}],
            },
        ]
        notes = cls.notes = [
            {"id": 1, "content": "test content 1", "user": "xizhan1", "event_id": 1, "is_root_cause": False},
            {"id": 2, "content": "test1 content 2", "user": "xizhan2", "event_id": 1, "is_root_cause": True},
            {"id": 3, "content": "test1 content 3", "user": "xizhan3", "event_id": 2, "is_root_cause": False},
            {"id": 4, "content": "test content 3", "user": "xizhan3", "event_id": 3, "is_root_cause": False},
        ]
        extend_event_infos = cls.extend_event_info = [
            {"id": 1, "related_interfaces": "host8\nTenGigabitEthernet5", "event_id": 1},
            {"id": 2, "related_interfaces": "host7\nTenGigabitEthernet3", "event_id": 2},
            {"id": 3, "related_interfaces": "host7\nTenGigabitEthernet5", "event_id": 3},
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.event2 = Event.objects.create(**events[2])
        cls.note0 = Note.objects.create(**notes[0])
        cls.note1 = Note.objects.create(**notes[1])
        cls.note2 = Note.objects.create(**notes[2])
        cls.note3 = Note.objects.create(**notes[3])
        cls.extend_event_info0 = ExtendEventInfo.objects.create(**extend_event_infos[0])
        cls.extend_event_info1 = ExtendEventInfo.objects.create(**extend_event_infos[1])
        cls.extend_event_info2 = ExtendEventInfo.objects.create(**extend_event_infos[2])
        cls.tag1 = EventTag.objects.create(id=1, name="netsec_console")
        cls.tag2 = EventTag.objects.create(id=2, name="trap")
        cls.event0.tags.add(cls.tag1)
        cls.event1.tags.add(cls.tag1, cls.tag2)

    def test_general(self):
        truth = {
            "id": 3,
            "network_code": "networkcodexxx2",
            "hostname": "host1",
            "device_status": "prod",
            "console": "netops",
            "alert_source": "zabbix",
            "brief": "brief_3",
            "extra": "extra",
            "first_alert_time": "2020-02-08T00:00:00Z",
            "last_alert_time": "2020-02-08T00:00:00Z",
            "alert_count": 1,
            "severity": "critical",
            "recovered": "nfl",
            "message": "message3",
            "operation_status": "troubleshooting",
            "flow_result_status": "no_result",
            "last_operator": "ryan",
            "operation_history": [{"1": "1"}],
            "latest_note": "test content 3",
            "note_count": 1,
            "is_root_cause": False,
            "ack_time_cost": 0,
            "respond_time_cost": 0,
            "troubleshooting_time_cost": 0,
            "rcd_time_cost": 0,
            "self_healing_time_cost": 0,
            "incident_ticket_no": "",
        }
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], 3)
        result = [r for r in body["results"] if r["id"] == 3][0]
        for k, v in truth.items():
            self.assertEqual(v, result[k], msg=k)

    def test_filter(self):
        filter_test_helper(self, self.test_data_set["filter"])

    def test_sorter(self):
        fields = [
            "id",
            "network_code",
            "hostname",
            "device_status",
            "console",
            "alert_source",
            "brief",
            "extra",
            "first_alert_time",
            "last_alert_time",
            "severity",
            "recovered",
            "message",
            "operation_status",
            "flow_result_status",
            "last_operator",
            "operation_history",
            "note",
            "ack_time_cost",
            "respond_time_cost",
            "troubleshooting_time_cost",
            "rcd_time_cost",
            "self_healing_time_cost",
            "incident_ticket_no",
        ]
        sorter_test_helper(self, fields)

    def test_filter_about_note_content(self):
        params = {
            "notes__content__contains": "1",
        }
        truth = [
            {"id": 2, "alert_count": 1, "latest_note": "test1 content 3", "note_count": 1, "is_root_cause": False},
            {"id": 1, "alert_count": 1, "latest_note": "test1 content 2", "note_count": 2, "is_root_cause": True},
        ]
        for k, v in params.items():
            resp = self.client.get(self.base_url, data={k: v})
            self.assertEqual(resp.status_code, 200)
            body = resp.data
            self.assertEqual(2, body["count"])
            result = [r for r in body["results"]][0]
            for k, v in truth[0].items():
                self.assertEqual(v, result[k], msg=k)

    def test_filter_about_extendeventinfo__related_interfaces(self):
        params = {"extendeventinfo__related_interfaces__icontains": "TenGigabitEthernet5"}
        truth = [
            {"id": 1, "related_interfaces": "host8\nTenGigabitEthernet5"},
            {"id": 3, "related_interfaces": "host7\nTenGigabitEthernet5"},
        ]
        for k, v in params.items():
            resp = self.client.get(self.base_url, data={k: v})
            self.assertEqual(resp.status_code, 200)
            body = resp.data
            self.assertEqual(2, body["count"])
            result = [r for r in body["results"]][1]
            print(result)
            for k, v in truth[0].items():
                self.assertEqual(v, result[k], msg=k)


class AlertEventUpdateTestCase(TestCase):
    event0: Event

    @classmethod
    def setUpTestData(cls):
        cls.base_url = "/lighthouse/api/v1/alert/event/"

        events = [
            {
                "id": 1,
                "network_code": "networkcodexxx1",
                "hostname": "host1",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_1",
                "first_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 8)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 8)),
                "alerts": [1],
                "severity": Event.CRITICAL,
                "message": "message3",
                "extra": "extra",
                "recovered": Event.NO_FURTHER_LOG,
                "operation_status": Event.SELF_HEALING,
                "operation_history": [
                    {"user": "test", "operation": Event.SELF_HEALING, "time": timezone.now().isoformat()}
                ],
            },
            {
                "id": 2,
                "network_code": "networkcodexxx1",
                "hostname": "host1",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_1",
                "first_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 8)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 8)),
                "alerts": [1],
                "severity": Event.CRITICAL,
                "message": "message3",
                "extra": "extra",
                "recovered": Event.NO_FURTHER_LOG,
                "operation_status": Event.SELF_HEALING,
                "incident_ticket_t_id": "TIDXXX",
                "operation_history": [
                    {"user": "test", "operation": Event.SELF_HEALING, "time": timezone.now().isoformat()}
                ],
            },
            {
                "id": 3,
                "network_code": "networkcodexxx3",
                "hostname": "host3",
                "device_status": "prod",
                "console": "netsec_console",
                "alert_source": "zabbix",
                "brief": "brief_3",
                "first_alert_time": timezone.make_aware(datetime.datetime(2024, 3, 8)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2024, 3, 8)),
                "alerts": [1],
                "severity": Event.CRITICAL,
                "message": "message3",
                "extra": "extra",
                "recovered": Event.NO_FURTHER_LOG,
                "operation_status": Event.SELF_HEALING,
                "incident_ticket_t_id": "TIDXXX",
                "operation_history": [
                    {"user": "test", "operation": Event.SELF_HEALING, "time": timezone.now().isoformat()}
                ],
            },
        ]
        cls.event0 = Event.objects.create(**events[0])
        cls.event1 = Event.objects.create(**events[1])
        cls.event2 = Event.objects.create(**events[2])

    def setUp(self) -> None:
        self.event0.refresh_from_db()

    def test_patch_flow_result_status_error(self):
        data = {Event.flow_result_status.field_name: Event.ERROR}
        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "self-healing-flow"},
        )

        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.event0.flow_result_status, Event.ERROR)
        self.assertEqual(self.event0.operation_status, Event.UNACK)
        self.assertEqual(self.event0.operation_history[-1].get("operation"), Event.UNACK)
        self.assertEqual(self.event0.operation_history[-1].get("user"), "self-healing-flow")

    def test_patch_flow_result_status_timeout(self):
        data = {Event.flow_result_status.field_name: Event.TIMEOUT}
        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "self-healing-flow"},
        )

        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.event0.flow_result_status, Event.TIMEOUT)
        self.assertEqual(self.event0.operation_status, Event.UNACK)
        self.assertEqual(self.event0.operation_history[-1].get("operation"), Event.UNACK)
        self.assertEqual(self.event0.operation_history[-1].get("user"), "self-healing-flow")

    def test_patch_flow_result_status_cancelled(self):
        data = {Event.flow_result_status.field_name: Event.CANCELLED}
        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "self-healing-flow"},
        )

        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.event0.flow_result_status, Event.CANCELLED)
        self.assertEqual(self.event0.operation_status, Event.UNACK)
        self.assertEqual(self.event0.operation_history[-1].get("operation"), Event.UNACK)
        self.assertEqual(self.event0.operation_history[-1].get("user"), "self-healing-flow")

    def test_patch_flow_result_status_done(self):
        data = {Event.flow_result_status.field_name: Event.DONE}
        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "self-healing-flow"},
        )

        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.event0.flow_result_status, Event.DONE)
        self.assertEqual(self.event0.operation_status, Event.RESOLVED)
        self.assertEqual(self.event0.operation_history[-1].get("operation"), Event.RESOLVED)
        self.assertEqual(self.event0.operation_history[-1].get("user"), "self-healing-flow")

    def test_patch_operation_status_and_flow_result_status_together(self):
        data = {Event.flow_result_status.field_name: Event.DONE, Event.operation_status.field_name: Event.RESOLVED}
        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "self-healing-flow"},
        )

        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 400)

    def test_patch_invalidate_flow_result_status(self):
        def sub_test_case(first_flow_result_status, second_flow_result_status):
            self.event0.flow_result_status = first_flow_result_status
            self.event0.save(update_fields=[Event.flow_result_status.field_name])
            data = {Event.flow_result_status.field_name: second_flow_result_status}
            response = self.client.patch(
                path="%s%s/" % (self.base_url, self.event0.id),
                data=json.dumps(data),
                content_type="application/json",
                **{"HTTP_USER": "self-healing-flow"},
            )
            self.event0.refresh_from_db()
            self.assertEqual(response.status_code, 400)

        first_flow_result_status_list = [Event.ERROR, Event.TIMEOUT, Event.CANCELLED, Event.DONE]
        second_flow_result_status_list = [Event.ERROR, Event.TIMEOUT, Event.CANCELLED, Event.DONE, Event.NO_RESULT]
        input_list = [
            (first_flow_result_status, second_flow_result_status)
            for first_flow_result_status in first_flow_result_status_list
            for second_flow_result_status in second_flow_result_status_list
        ]
        for input in input_list:
            sub_test_case(*input)

    @patch("gns_api.snow.SNow.get_incident_ticket_number", return_value=True)
    def test_patch_incident_ticket_no(self, mock_is_incident_num_validate):
        incident_ticket_t_id = "TID000000000001"
        data = {Event.incident_ticket_t_id.field_name: incident_ticket_t_id}

        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xx"},
        )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(incident_ticket_t_id, self.event0.incident_ticket_t_id)
        mock_is_incident_num_validate.assert_called_once_with(
            f"x_ebay_message_bus_msb_transaction_id={incident_ticket_t_id}"
        )

    @patch("gns_api.snow.SNow.get_incident_ticket_number", side_effect=IncidentTicketNumberIsNotCorrect())
    def test_patch_by_invalidated_incident_ticket_t_id(self, mock_is_incident_num_validate):
        incident_ticket_t_id = "TID000000000001"

        data = {Event.incident_ticket_t_id.field_name: incident_ticket_t_id}

        response = self.client.patch(
            path="%s%s/" % (self.base_url, self.event0.id),
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xx"},
        )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual("", self.event0.incident_ticket_no)
        self.assertEqual("", self.event0.incident_ticket_t_id)
        mock_is_incident_num_validate.assert_called_once_with(
            f"x_ebay_message_bus_msb_transaction_id={incident_ticket_t_id}"
        )

    def test_create_incident_ticket(self):
        # incident_ticket_no = "INC000000000001"
        incident_ticket_t_id = "transaction_id0001100"
        data = {"event_id": self.event0.id}
        with patch("gns_api.snow.SNow.create_incident_ticket") as mock_1:
            with patch("utils.snow.SNowHandler._get_subtype") as mock_2:
                mock_1.return_value = incident_ticket_t_id
                mock_2.return_value = "LAN"

                response = self.client.post(
                    path=f"{self.base_url}incident_ticket/",
                    data=json.dumps(data),
                    content_type="application/json",
                    **{"HTTP_USER": "cwang14", "HTTP_FIRSTNAME": "Cheng", "HTTP_LASTNAME": "Wang"},
                )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(incident_ticket_t_id, response.data["incident_ticket_t_id"])

    def test_create_incident_ticket_when_incident_transaction_id_already_exist(self):
        data = {"event_id": self.event1.id}

        response = self.client.post(
            path=f"{self.base_url}incident_ticket/",
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "cwang14", "HTTP_FIRSTNAME": "Cheng", "HTTP_LASTNAME": "Wang"},
        )
        self.event1.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual("TIDXXX", self.event1.incident_ticket_t_id)

    @patch("gns_api.snow.SNow.create_incident_ticket", side_effect=HTTPError())
    def test_create_incident_ticket_with_create_incident_failed(self, mock_create_ticket):
        data = {"event_id": self.event0.id}

        response = self.client.post(
            path=f"{self.base_url}incident_ticket/",
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "cwang14", "HTTP_FIRSTNAME": "Cheng", "HTTP_LASTNAME": "Wang"},
        )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual("", self.event0.incident_ticket_no)
        mock_create_ticket.assert_called_once_with(
            {
                "source": "lighthouse",
                "table": "u_import_incident",
                "payload": {
                    "short_description": "host1 -- brief_1",
                    "description": "message3",
                    "state": "New",
                    "requester": "Cheng Wang",
                    "reported_by": "Lighthouse",
                    "assignment_group": "Corp NetOps",
                    "assigned_to": "Cheng Wang",
                    "incident_class": "Class 5",
                    "category": "Restore",
                    "cat": "Corp NetOps",
                    "type": "Restore",
                    "subtype": "LAN",
                    "cis": ["host1"],
                    "workstream": "Corp NetOps",
                },
            }
        )

    @patch("gns_api.snow.SNow.create_incident_ticket", side_effect=HTTPError())
    def test_create_incident_ticket_with_assignee_incident_failed(self, mock_create_ticket):
        data = {"event_id": self.event0.id}

        response = self.client.post(
            path=f"{self.base_url}incident_ticket/",
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "cwang14", "HTTP_FIRSTNAME": "Cheng", "HTTP_LASTNAME": "Wang"},
        )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual("", self.event0.incident_ticket_no)
        mock_create_ticket.assert_called_once_with(
            {
                "source": "lighthouse",
                "table": "u_import_incident",
                "payload": {
                    "short_description": "host1 -- brief_1",
                    "description": "message3",
                    "state": "New",
                    "requester": "Cheng Wang",
                    "reported_by": "Lighthouse",
                    "assignment_group": "Corp NetOps",
                    "assigned_to": "Cheng Wang",
                    "incident_class": "Class 5",
                    "category": "Restore",
                    "cat": "Corp NetOps",
                    "type": "Restore",
                    "subtype": "LAN",
                    "cis": ["host1"],
                    "workstream": "Corp NetOps",
                },
            }
        )

    def test_create_incident_ticket_with_invalidate_body(self):
        incident_ticket_no = "INC000000000001"
        data = {"invalidated_field": self.event0.id}
        with patch("gns_api.snow.SNow.create_incident_ticket") as mock_1:
            with patch("gns_api.snow.SNow.get_incident_ticket") as mock_2:
                mock_1.return_value = "transaction_id001"
                mock_2.return_value = {"result": [{"number": incident_ticket_no}]}

            response = self.client.post(
                path=f"{self.base_url}incident_ticket/",
                data=json.dumps(data),
                content_type="application/json",
                **{"HTTP_USER": "cwang14", "HTTP_FIRSTNAME": "Cheng", "HTTP_LASTNAME": "Wang"},
            )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 400)
        self.assertEqual("", self.event0.incident_ticket_no)

    def test_update_incident_ticket_number_tid(self):
        incident_ticket_no = "INC0001100"
        incident_ticket_t_id = "transaction_id0001100"
        data = {
            "event_id": self.event2.id,
            "incident_ticket_t_id": incident_ticket_t_id,
            "incident_ticket_no": incident_ticket_no,
        }

        response = self.client.patch(
            path=f"{self.base_url}update_ticket_number_tid/",
            data=json.dumps(data),
            content_type="application/json",
        )
        self.event0.refresh_from_db()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(incident_ticket_no, response.data["incident_ticket_no"])
        self.assertEqual(incident_ticket_t_id, response.data["incident_ticket_t_id"])

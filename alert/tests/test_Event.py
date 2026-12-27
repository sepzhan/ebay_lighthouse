# coding:utf-8
__author__ = "cwang14"

import datetime
from unittest.mock import patch

from django.db.models import Q
from django.test import TestCase

from alert.models import Event, EventTag, ExtendEventInfo

from ..utils.const import PROD
from ..utils.structures import Device


class EventTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.event_0 = Event()
        cls.event_1 = Event()
        cls.extendeventinfo_0 = ExtendEventInfo()

    @classmethod
    def setUp(cls):
        cls.device0 = Device(1, "a", "host0", PROD, "type0", "model0", "1.1.1.1", "")
        cls.alert = {
            "device": cls.device0,
            "severity": "warning",
            "message": "xxx",
            "brief": "xxx",
            "time": datetime.datetime.now(),
            "recovered": "no",
            "extra": "xxx",
            "tags": EventTag(),
        }
        known_class = ~Q(brief=Event.UNCLASSIFIED)
        same_event_class = Q(hostname=cls.alert["device"].hostname, brief=cls.alert["brief"], extra=cls.alert["extra"])
        not_finish = ~Q(operation_status=Event.RESOLVED)
        cls.condition_with_not_finish = Q(known_class, same_event_class, not_finish)
        cls.condition_without_not_finish = Q(known_class, same_event_class)

    @patch("alert.models.Event.objects.filter")
    @patch("alert.models.Event.create_new_event")
    def test_get_or_create_by_alert_when_no_same_class_event_exist(self, mock_create_new_event, mock_filter):
        mock_filter.return_value.order_by.return_value.first.return_value = None
        mock_create_new_event.return_value = self.event_0

        result = Event.get_or_create_by_alert(self.alert)
        self.assertEqual(result, self.event_0)
        mock_create_new_event.assert_called_once_with(self.alert)
        mock_filter.assert_called_once_with(self.condition_with_not_finish)

    def test_get_or_create_by_alert_when_harmless_alert_harmless_event(self):
        alert_time_str = "2020-01-01T00:00:00+00:00"
        alert_time = datetime.datetime.fromisoformat(alert_time_str)
        event = {
            "id": 1,
            "network_code": "x",
            "hostname": "host0",
            "device_status": "prod",
            "console": "netsec_console",
            "alert_source": "zabbix",
            "brief": "xxx",
            "first_alert_time": alert_time,
            "last_alert_time": alert_time,
            "alerts": [1],
            "operation_history": [],
            "severity": Event.HARMLESS,
            "message": "...",
            "extra": "xxx",
            "recovered": Event.NOT_RECOVERED,
            "operation_status": Event.UNACK,
        }
        event_harmless = Event.objects.create(**event)
        self.alert["severity"] = Event.HARMLESS
        self.alert["console"] = "netsec_console"
        self.alert["related_interfaces"] = ""
        result = Event.get_or_create_by_alert(self.alert)
        self.assertEqual(event_harmless, result)

    def test_get_or_create_by_alert_when_unharmless_alert_unharmless_event(self):
        alert_time_str = "2020-01-01T00:00:00+00:00"
        alert_time = datetime.datetime.fromisoformat(alert_time_str)
        event = {
            "id": 1,
            "network_code": "x",
            "hostname": "host0",
            "device_status": "prod",
            "console": "netsec_console",
            "alert_source": "zabbix",
            "brief": "xxx",
            "first_alert_time": alert_time,
            "last_alert_time": alert_time,
            "alerts": [1],
            "operation_history": [],
            "severity": Event.WARNING,
            "message": "...",
            "extra": "xxx",
            "recovered": Event.NOT_RECOVERED,
            "operation_status": Event.UNACK,
        }
        event_unharmless = Event.objects.create(**event)
        self.alert["severity"] = Event.WARNING
        self.alert["related_interfaces"] = ""
        result = Event.get_or_create_by_alert(self.alert)
        self.assertEqual(event_unharmless, result)

    @patch("alert.models.ExtendEventInfo.create_new_extendeventinfo")
    @patch("alert.models.Event.objects.filter")
    @patch("alert.models.Event.create_new_event")
    def test_get_or_create_by_alert_when_unharmless_alert_harmless_event(
        self, mock_create_new_event, mock_filter, mock_create_new_extendeventinfo
    ):
        event_harmless = Event(severity=Event.HARMLESS)
        mock_create_new_event.return_value = self.event_0
        mock_create_new_extendeventinfo.return_value = self.extendeventinfo_0
        mock_filter.return_value.order_by.return_value.first.return_value = event_harmless
        self.alert["severity"] = Event.WARNING
        result = Event.get_or_create_by_alert(self.alert)
        mock_filter.assert_called_once_with(self.condition_with_not_finish)
        mock_create_new_event.assert_called_once_with(self.alert)
        self.assertEqual(self.event_0, result)

    @patch("alert.models.ExtendEventInfo.create_new_extendeventinfo")
    @patch("alert.models.Event.objects.filter")
    @patch("alert.models.Event.create_new_event")
    def test_get_or_create_by_alert_when_harmless_alert_unharmless_event(
        self, mock_create_new_event, mock_filter, mock_create_new_extendeventinfo
    ):
        event_harmless = Event(severity=Event.HARMLESS)
        mock_create_new_event.return_value = self.event_0
        mock_create_new_extendeventinfo.return_value = self.extendeventinfo_0
        mock_filter.return_value.order_by.return_value.first.return_value = event_harmless
        self.alert["severity"] = Event.WARNING
        result = Event.get_or_create_by_alert(self.alert)
        mock_filter.assert_called_once_with(self.condition_with_not_finish)
        mock_create_new_event.assert_called_once_with(self.alert)
        self.assertEqual(self.event_0, result)

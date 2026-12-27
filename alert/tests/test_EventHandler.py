# coding:utf-8
__author__ = "cwang14"

import json
import os

from django.test import TestCase
from freezegun import freeze_time

from ..consumer.consumer_handlers.flow_event_handler import FlowEventHandler
from ..models import Event
from ..utils.structures import Device, EventResult


class EventHandlerTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.test_data = json.loads(open(os.path.join(base_dir, "data_EventHandler.json")).read())
        event_dict = cls.test_data["event"]
        cls.event = Event.objects.create(**event_dict)
        event_result_1 = {"from_": "self-healing", "event_id": 1, "flow_result_status": "done"}
        cls.event_result: EventResult = {**event_result_1}

    @freeze_time("2012-01-01 00:00:10")
    def test_handle_event_result(self):
        FlowEventHandler().handle(self.event_result)
        self.event.refresh_from_db()
        self.assertEqual(Event.RESOLVED, self.event.operation_status)
        self.assertEqual(
            self.event.operation_history,
            [{"time": "2012-01-01T00:00:10+00:00", "user": "lighthouse", "operation": "done"}],
        )
        self.assertEqual(10, self.event.self_healing_time_cost)

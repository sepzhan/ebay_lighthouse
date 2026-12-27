import json
import os
import re

import responses
from django.test import TestCase

from ..consumer.consumer_parsers import ZabbixParser
from ..consumer.consumers.alert_consumer import AlertConsumer
from ..models import Event
from ..utils.const import MAINTAIN, PROD


class AlertAggregateTestCase(TestCase):
    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        base_dir = os.path.dirname(__file__)
        cls.alert_parser = ZabbixParser()
        cls.sso_resp = dict(
            method=responses.POST,
            url=re.compile(".*/as/token.oauth2"),
            body=json.dumps({"access_token": "XX", "token_type": "Bearer", "expires_in": 3599}),
        )
        cls.device_resp = dict(
            method=responses.GET,
            url=re.compile(".*/lighthouse/api/v1/network/device/"),
            body=json.dumps(
                {
                    "results": [
                        {
                            "id": 1,
                            "location__network_code": "x",
                            "name": "aaa",
                            "dev_class": "x",
                            "device_model__pid": "x",
                            "status": PROD,
                            "mgmt_ip": "1.1.1.1",
                            "controller_name": "",
                        }
                    ]
                }
            ),
            content_type="application/json",
        )

        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_AlertHandler.json")).read())

    @responses.activate
    def test_aggregate_continuous_message(self):
        message1 = self.test_data_set["aggregate_continuous_message"][0]
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        alert1 = self.alert_parser.parse(message1)
        event = AlertConsumer().aggregate(alert1)

        message2 = self.test_data_set["aggregate_continuous_message"][2]
        alert2 = self.alert_parser.parse(message2)
        event2 = AlertConsumer().aggregate(alert2)

        self.assertEqual(event.hostname, alert1["device"].hostname)
        self.assertEqual(event.device_status, alert1["device"].device_status)
        self.assertEqual(event.network_code, alert1["device"].network_code)
        self.assertEqual(event.console, alert1["console"])
        self.assertEqual(event.alert_source, alert1["alert_source"])
        self.assertEqual(event.brief, alert1["brief"])
        self.assertEqual(event.extra, alert1["extra"])
        self.assertEqual(event.first_alert_time, alert1["time"])
        self.assertEqual(event.last_alert_time, alert1["time"])
        self.assertEqual(event.alerts, [1])
        self.assertEqual(event2.alerts, [2])
        self.assertEqual(event.severity, alert1["severity"].lower())
        self.assertEqual(event.recovered, alert1["recovered"])
        self.assertEqual(event.message, alert1["message"])

        message3 = self.test_data_set["aggregate_continuous_message"][1]
        alert3 = self.alert_parser.parse(message3)
        event3 = AlertConsumer().aggregate(alert3)
        self.assertEqual(event.last_alert_time, alert2["time"])
        self.assertEqual(event3.alerts, [3])

    @responses.activate
    def test_aggregate_new_event(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        message1 = self.test_data_set["aggregate_new_event"][0]
        alert1 = self.alert_parser.parse(message1)
        event = AlertConsumer().aggregate(alert1)

        message2 = self.test_data_set["aggregate_new_event"][2]
        alert2 = self.alert_parser.parse(message2)
        event2 = AlertConsumer().aggregate(alert2)

        self.assertEqual(event.hostname, alert1["device"].hostname)
        self.assertEqual(event.device_status, alert1["device"].device_status)
        self.assertEqual(event.network_code, alert1["device"].network_code)
        self.assertEqual(event.brief, alert1["brief"])
        self.assertEqual(event.extra, alert1["extra"])
        self.assertEqual(event.first_alert_time, alert1["time"])
        self.assertEqual(event.last_alert_time, alert1["time"])
        self.assertEqual(event.alerts, [1])
        self.assertEqual(event2.alerts, [2])
        self.assertEqual(event.severity, alert1["severity"].lower())
        self.assertEqual(event.recovered, alert1["recovered"])
        self.assertEqual(event.message, alert1["message"])
        event.operation_status = Event.RESOLVED
        event.save()

        message2 = self.test_data_set["aggregate_new_event"][1]
        alert2 = self.alert_parser.parse(message2)
        event = AlertConsumer().aggregate(alert2)
        self.assertNotEqual(event.first_alert_time, alert1["time"])

        self.assertEqual(event.hostname, alert2["device"].hostname)
        self.assertEqual(event.device_status, alert2["device"].device_status)
        self.assertEqual(event.network_code, alert2["device"].network_code)
        self.assertEqual(event.brief, alert2["brief"])
        self.assertEqual(event.extra, alert2["extra"])
        self.assertEqual(event.first_alert_time, alert2["time"])
        self.assertEqual(event.last_alert_time, alert2["time"])
        self.assertEqual(event.alerts, [1])
        self.assertEqual(event.severity, alert2["severity"].lower())
        self.assertEqual(event.recovered, alert2["recovered"])
        self.assertEqual(event.message, alert2["message"])

    @responses.activate
    def test_aggregate_harmless_alert_into_harmless_event(self):
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        message1 = self.test_data_set["aggregate_harmless_alert_into_harmless_event"][0]
        alert1 = self.alert_parser.parse(message1)
        event1 = AlertConsumer().aggregate(alert1)
        self.assertEqual(event1.hostname, alert1["device"].hostname)
        self.assertEqual(event1.device_status, alert1["device"].device_status)
        self.assertEqual(event1.network_code, alert1["device"].network_code)
        self.assertEqual(event1.brief, alert1["brief"])
        self.assertEqual(event1.extra, alert1["extra"])
        self.assertEqual(event1.first_alert_time, alert1["time"])
        self.assertEqual(event1.last_alert_time, alert1["time"])
        self.assertEqual(event1.alerts, [1])
        self.assertEqual(event1.severity, alert1["severity"].lower())
        self.assertEqual(event1.recovered, alert1["recovered"])
        self.assertEqual(event1.message, alert1["message"])
        # event.operation_status = Event.RESOLVED
        # event.save()

        message2 = self.test_data_set["aggregate_harmless_alert_into_harmless_event"][1]
        alert2 = self.alert_parser.parse(message2)
        event2 = AlertConsumer().aggregate(alert2)
        self.assertNotEqual(event2.first_alert_time, alert2["time"])
        self.assertEqual(event2.first_alert_time, alert1["time"])

        self.assertEqual(event2.hostname, alert2["device"].hostname)
        self.assertEqual(event2.device_status, alert2["device"].device_status)
        self.assertEqual(event2.network_code, alert2["device"].network_code)
        self.assertEqual(event2.brief, alert2["brief"])
        self.assertEqual(event2.extra, alert2["extra"])
        self.assertEqual(event2.last_alert_time, alert2["time"])
        self.assertEqual(event2.alerts, [2])
        self.assertEqual(event2.severity, alert2["severity"].lower())
        self.assertEqual(event2.recovered, alert2["recovered"])
        self.assertEqual(event2.message, alert2["message"])

        self.assertEqual(event1.id, event2.id)

    @responses.activate
    def test_aggregate_recovered_message(self):
        message1 = self.test_data_set["aggregate_recovered_message"][0]
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        alert1 = self.alert_parser.parse(message1)
        event = AlertConsumer().aggregate(alert1)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.NOT_RECOVERED)

        message2 = self.test_data_set["aggregate_recovered_message"][1]
        alert2 = self.alert_parser.parse(message2)
        event = AlertConsumer().aggregate(alert2)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.RECOVERED)

        message3 = self.test_data_set["aggregate_recovered_message"][2]
        alert3 = self.alert_parser.parse(message3)
        event = AlertConsumer().aggregate(alert3)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.RECOVERED)

        message4 = self.test_data_set["aggregate_recovered_message"][3]
        alert4 = self.alert_parser.parse(message4)
        event = AlertConsumer().aggregate(alert4)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.FLAPPING)

        message5 = self.test_data_set["aggregate_recovered_message"][4]
        alert5 = self.alert_parser.parse(message5)
        event = AlertConsumer().aggregate(alert5)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.FLAPPING)

        message6 = self.test_data_set["aggregate_recovered_message"][5]
        alert6 = self.alert_parser.parse(message6)
        event = AlertConsumer().aggregate(alert6)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.FLAPPING)

        message7 = self.test_data_set["aggregate_recovered_message"][6]
        alert7 = self.alert_parser.parse(message7)
        event = AlertConsumer().aggregate(alert7)
        self.assertEqual(len(event.alerts), 1)
        self.assertEqual(event.recovered, Event.FLAPPING)

    @responses.activate
    def test_aggregate_different_class_message(self):
        message1 = self.test_data_set["aggregate_different_class_message"][0]
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        alert1 = self.alert_parser.parse(message1)
        event1 = AlertConsumer().aggregate(alert1)
        self.assertEqual(len(event1.alerts), 1)
        self.assertEqual(event1.recovered, Event.NOT_RECOVERED)
        message2 = self.test_data_set["aggregate_different_class_message"][1]
        alert2 = self.alert_parser.parse(message2)
        event2 = AlertConsumer().aggregate(alert2)
        self.assertEqual(len(event2.alerts), 1)
        self.assertEqual(event2.recovered, Event.NOT_RECOVERED)
        self.assertEqual(event1.recovered, Event.NOT_RECOVERED)

    @responses.activate
    def test_aggregate_unclassified_message(self):
        message1 = self.test_data_set["aggregate_unclassified_message"][0]
        responses.add(**self.sso_resp)
        responses.add(**self.device_resp)
        alert1 = self.alert_parser.parse(message1)
        event1 = AlertConsumer().aggregate(alert1)
        self.assertEqual(len(event1.alerts), 1)
        message2 = self.test_data_set["aggregate_unclassified_message"][1]
        alert2 = self.alert_parser.parse(message2)
        event2 = AlertConsumer().aggregate(alert2)
        self.assertEqual(len(event2.alerts), 1)
        self.assertEqual(event2.recovered, Event.NOT_RECOVERED)
        self.assertEqual(event1.recovered, Event.NOT_RECOVERED)

    @responses.activate
    def test_aggregate_stop_maintain_device_message(self):
        responses.add(**self.sso_resp)
        device_resp = self.device_resp.copy()
        device_resp["body"] = json.dumps(
            {
                "results": [
                    {
                        "id": 1,
                        "location__network_code": "x",
                        "name": "aaa",
                        "dev_class": "x",
                        "device_model__pid": "x",
                        "status": MAINTAIN,
                        "mgmt_ip": "1.1.1.1",
                        "controller_name": "",
                    }
                ]
            }
        )
        responses.add(**device_resp)
        message1 = self.test_data_set["aggregate_stop_maintain_device_message"][0]
        alert1 = self.alert_parser.parse(message1)
        event1 = AlertConsumer().aggregate(alert1)
        self.assertEqual(len(event1.alerts), 1)
        self.assertEqual(event1.severity, Event.HARMLESS)
        device_resp["body"] = json.dumps(
            {
                "results": [
                    {
                        "location__network_code": "x",
                        "name": "aaa",
                        "dev_class": "x",
                        "device_model__pid": "x",
                        "status": PROD,
                    }
                ]
            }
        )
        responses.add(**device_resp)
        message2 = self.test_data_set["aggregate_stop_maintain_device_message"][1]
        alert2 = self.alert_parser.parse(message2)
        event2 = AlertConsumer().aggregate(alert2)
        self.assertEqual(len(event2.alerts), 1)
        self.assertEqual(event2.severity, Event.CRITICAL)

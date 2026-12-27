import datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from ..models import ArchivedEvent, Event
from ..tasks import archive_events


class ArchivedEventTestCase(TestCase):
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
                "first_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 6)),
                "last_alert_time": timezone.make_aware(datetime.datetime(2020, 2, 6)),
                "alerts": [1],
                "severity": Event.WARNING,
                "message": "message1",
                "extra": "extra",
                "recovered": Event.RECOVERED,
                "last_operator": "jim",
                "operation_status": Event.CLOSED,
                "operation_history": [{"1": "1"}],
            },
            {
                "id": 2,
                "network_code": "1",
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
            {
                "id": 3,
                "network_code": "1",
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
        for e in events:
            Event.objects.create(**e)

    @patch("alert.tasks.misc_tasks.logger")
    def test_archive(self, mock_info_log):
        archive_events()
        info_log_1 = "archived event 1"
        info_log_2 = "archived event 2"
        self.assertIn(info_log_1, [i.args[0] for i in mock_info_log.info.call_args_list])
        self.assertIn(info_log_2, [i.args[0] for i in mock_info_log.info.call_args_list])
        self.assertEqual(2, ArchivedEvent.objects.count())
        self.assertEqual(1, Event.objects.count())

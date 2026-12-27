import datetime
from unittest.mock import MagicMock, patch

from django.conf import settings
from django.core.cache import cache
from django.test import TestCase
from freezegun import freeze_time

from alert.models import TemporaryAlert
from alert.pipeline import ApUptimePipeline
from alert.tasks import verify_alerts
from alert.tasks.ap_down_alert_verify_task import (
    classify_alerts,
    do_verify_in_cache,
    handle_async_verify,
    handle_verified_alert,
    request_async_verify,
)


class ApDownAlertRedundancyTestCase(TestCase):
    def setUp(self):
        self.freeze_now = int(datetime.datetime.now().timestamp())
        self.freeze_request_at = self.freeze_now - 4 * 60
        dt_object = datetime.datetime.fromtimestamp(self.freeze_now)
        self.fake_now = dt_object.strftime("%Y-%m-%d %H:%M:%S")

        invalidated_alert = {
            "alert": {
                "device": [1, "", "ap1", "", "", "", "", "wlc1"],
                "time": self.fake_now,
                "original_alert": {"time": self.fake_now},
            },
            "type": settings.AP_DOWN_ALERT_TYPE,
            "request_at": 0,
            "status": TemporaryAlert.INVALIDATED,
        }
        self.invalidated_alert_obj = TemporaryAlert.objects.create(**invalidated_alert)

        timeout_alert = {
            "alert": {
                "device": [1, "", "ap2", "", "", "", "", "wlc1"],
                "time": self.fake_now,
                "original_alert": {"time": self.fake_now},
            },
            "type": settings.AP_DOWN_ALERT_TYPE,
            "request_at": 0,
            "status": TemporaryAlert.VERIFYING,
        }
        self.timeout_alert_obj = TemporaryAlert.objects.create(**timeout_alert)

        verifying_alert = {
            "alert": {
                "device": [1, "", "ap3", "", "", "", "", "wlc1"],
                "time": self.fake_now,
                "original_alert": {"time": self.fake_now},
            },
            "type": settings.AP_DOWN_ALERT_TYPE,
            "request_at": self.freeze_request_at,
            "status": TemporaryAlert.VERIFYING,
        }
        self.verifying_alert_obj = TemporaryAlert.objects.create(**verifying_alert)

        unverified_alert = {
            "alert": {
                "device": [1, "", "ap4", "", "", "", "", "wlc1"],
                "time": self.fake_now,
                "original_alert": {"time": self.fake_now},
            },
            "type": settings.AP_DOWN_ALERT_TYPE,
            "request_at": None,
            "status": TemporaryAlert.UNVERIFIED,
        }
        self.unverified_alert_obj = TemporaryAlert.objects.create(**unverified_alert)

    @patch("alert.tasks.ap_down_alert_verify_task.classify_alerts")
    @patch("alert.tasks.ap_down_alert_verify_task.do_verify_in_cache")
    @patch("alert.tasks.ap_down_alert_verify_task.handle_async_verify", return_value=None)
    @patch("alert.tasks.ap_down_alert_verify_task.request_async_verify", return_value=None)
    @patch("alert.tasks.ap_down_alert_verify_task.handle_timeout_alert", return_value=None)
    def test_verify_alerts(
        self,
        mock_handle_timeout_alert,
        mock_request_async_verify,
        mock_handle_async_verify,
        mock_do_verify_in_cache,
        mock_classify_alerts,
    ):

        mock_classify_alerts.return_value = [
            [self.unverified_alert_obj],
            [self.verifying_alert_obj],
            [self.timeout_alert_obj],
        ]
        mock_do_verify_in_cache.return_value = [self.unverified_alert_obj]

        verify_alerts()

        mock_do_verify_in_cache.assert_called_once()

        args, _ = mock_handle_timeout_alert.call_args
        self.assertEqual(args[0], [self.timeout_alert_obj])

        args, _ = mock_handle_async_verify.call_args
        self.assertEqual(args[0], [self.verifying_alert_obj])

        mock_request_async_verify.assert_called_once_with([self.unverified_alert_obj])

        self.assertEqual(
            TemporaryAlert.objects.filter(type=settings.AP_DOWN_ALERT_TYPE, status=TemporaryAlert.INVALIDATED).exists(),
            True,
        )

    def test_classify_alerts(self):
        with freeze_time(self.fake_now):
            ap_alerts = TemporaryAlert.objects.filter(
                type=settings.AP_DOWN_ALERT_TYPE, status__in=[TemporaryAlert.UNVERIFIED, TemporaryAlert.VERIFYING]
            ).all()
            current_unverified_alerts, current_verifying_alerts, timeout_alerts = classify_alerts(ap_alerts)
            self.assertEqual([self.unverified_alert_obj], current_unverified_alerts)
            self.assertEqual([self.verifying_alert_obj], current_verifying_alerts)
            self.assertEqual([self.timeout_alert_obj], timeout_alerts)

    @patch("alert.tasks.ap_down_alert_verify_task.ApUptimeConsumer.install_pipeline")
    @patch("alert.tasks.ap_down_alert_verify_task.ApUptimeConsumer.run_multiple_times")
    def test_handle_async_verify(self, mock_consumer, mock_consumer2):
        current_verifying_alerts = [self.verifying_alert_obj]
        handle_async_verify(current_verifying_alerts)
        mock_consumer.assert_called_once_with(count=11, is_recreate_conn=True)
        mock_consumer2.assert_called_once()

    def test_ap_uptime_pipeline_uptime_less_than_10_minutes(self):
        raw_data = {
            "category": "ap_uptime",
            "controller_name": "wlc1",
            "timestamp": self.freeze_request_at,
            "ap_uptime_list": [{"status": "up", "ap_name": "ap3", "uptime": 10}],
        }

        pipeline = ApUptimePipeline()
        pipeline.load_mapping_cache({"wlc1": {"ap3": [self.verifying_alert_obj]}})
        data = pipeline.do_parse(raw_data)
        self.assertEqual(
            {
                "ap_uptime_list": [{"ap_name": "ap3", "uptime": 10}],
                "controller_name": "wlc1",
                "timestamp": self.freeze_request_at,
            },
            data,
        )
        pipeline.do_handle(data)

        self.verifying_alert_obj.refresh_from_db()
        self.assertEqual(TemporaryAlert.VALIDATED, self.verifying_alert_obj.status)

    def test_handle_async_verify_status_is_down(self):
        raw_data = {
            "category": "ap_uptime",
            "controller_name": "wlc1",
            "timestamp": self.freeze_request_at,
            "ap_uptime_list": [{"status": "down", "ap_name": "ap3", "uptime": 11 * 60}],
        }

        pipeline = ApUptimePipeline()
        pipeline.load_mapping_cache({"wlc1": {"ap3": [self.verifying_alert_obj]}})
        data = pipeline.do_parse(raw_data)
        self.assertEqual(
            {
                "ap_uptime_list": [{"ap_name": "ap3", "uptime": 0}],
                "controller_name": "wlc1",
                "timestamp": self.freeze_request_at,
            },
            data,
        )
        pipeline.do_handle(data)

        self.verifying_alert_obj.refresh_from_db()
        self.assertEqual(TemporaryAlert.VALIDATED, self.verifying_alert_obj.status)

    @patch("alert.tasks.ap_down_alert_verify_task.NetBrainHandler.trigger_qapp")
    def test_request_async_verify(self, mock_trigger_qapp):
        with freeze_time(self.fake_now):
            need_to_verify_alerts = [self.unverified_alert_obj]
            request_async_verify(need_to_verify_alerts)
            self.assertEqual(mock_trigger_qapp.call_count, 1)

            first_call_args, first_call_kwargs = mock_trigger_qapp.call_args_list[0]

            self.assertEqual(
                first_call_args,
                (settings.CHECK_AP_UPTIME_QAPP_NAME, {"controller_name": "wlc1", "timestamp": self.freeze_now}),
            )
            self.assertEqual(first_call_kwargs.get("key"), None)

            self.unverified_alert_obj.refresh_from_db()
            self.assertEqual(TemporaryAlert.VERIFYING, self.unverified_alert_obj.status)

    def test_do_verify_in_cache(self):
        current_unverified_alerts = [self.unverified_alert_obj]
        cache.set(f"{settings.AP_UPTIME_PREFIX}:ap4", 1)
        do_verify_in_cache(current_unverified_alerts)
        cache.delete(f"{settings.AP_UPTIME_PREFIX}:ap4")

        self.unverified_alert_obj.refresh_from_db()
        self.assertEqual(TemporaryAlert.VALIDATED, self.unverified_alert_obj.status)

    @patch("alert.consumer.consumers.alert_consumer.AlertConsumer")
    def test_handle_verified_alert(self, mock_alert_consumer):
        handled_alerts = [
            {
                "alert": {
                    "device": [1, "", "ap1", "", "", "", "", "wlc1"],
                    "time": self.fake_now,
                    "original_alert": {"time": self.fake_now},
                },
                "type": settings.AP_DOWN_ALERT_TYPE,
                "request_at": 0,
                "status": TemporaryAlert.VALIDATED,
            },
            {
                "alert": {
                    "device": [1, "", "ap1", "", "", "", "", "wlc1"],
                    "time": self.fake_now,
                    "original_alert": {"time": self.fake_now},
                },
                "type": settings.AP_DOWN_ALERT_TYPE,
                "request_at": 0,
                "status": TemporaryAlert.TIMEOUT,
            },
        ]
        self.validated_alert_obj = TemporaryAlert.objects.create(**handled_alerts[0])
        self.timeout_alert_obj = TemporaryAlert.objects.create(**handled_alerts[1])

        mock_consumer = MagicMock()
        mock_alert_consumer.return_value = mock_consumer

        handle_verified_alert()

        self.assertEqual(2, mock_consumer.handle_alert.call_count)
        self.validated_alert_obj.refresh_from_db()
        self.assertEqual(TemporaryAlert.HANDLED, self.validated_alert_obj.status)
        self.timeout_alert_obj.refresh_from_db()
        self.assertEqual(TemporaryAlert.HANDLED, self.timeout_alert_obj.status)

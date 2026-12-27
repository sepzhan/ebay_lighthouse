# coding:utf-8
__author__ = "cwang14"

import json
import os
from datetime import datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from network.models import Device
from network.pipeline import ApLivenessResultPipeline
from network.tasks.liveness_check_task import (
    handle_expire_check_device,
    trigger_qapp_to_check_ap_liveness,
)


class TestLivenessCheck(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        loaded_data = json.loads(open(os.path.join(base_dir, "data_LivenessCheck.json")).read())
        cls.ap0 = Device.objects.create(**loaded_data["devices"][0])
        cls.controller0 = Device.objects.create(**loaded_data["devices"][1])
        cls.ap1 = Device.objects.create(**loaded_data["devices"][2])
        cls.ap2 = Device.objects.create(**loaded_data["devices"][3])
        cls.ap3 = Device.objects.create(**loaded_data["devices"][4])

    @patch("utils.nbapi.NetBrainHandler.trigger_qapp")
    def test_trigger_qapp_to_check_ap_liveness(self, mock_trigger_qapp):
        freeze_datetime = datetime(2020, 7, 17)
        with freeze_time(freeze_datetime):
            trigger_qapp_to_check_ap_liveness()
            mock_trigger_qapp.assert_called_once_with("Qapp-fetch-ap-liveness-from-wlc", {"name": "host1"})
            self.ap0.refresh_from_db()
            self.assertEqual(Device.CHECKING, self.ap0.liveness)
            self.assertEqual(timezone.now(), self.ap0.liveness_check_start_datetime)

    @patch("utils.mq.RetryRabbitMQClient.publish")
    def test_ap_liveness_result_pipeline(self, mock_send_alert):
        data = {"ap_status": [{"name": self.ap1.name, "status": "up"}, {"name": self.ap2.name, "status": "down"}]}
        freeze_datetime = datetime(2020, 7, 17)
        with freeze_time(freeze_datetime):
            ApLivenessResultPipeline().do_handle(data)
        data = {
            "status": "1",
            "from": "lighthouse",
            "text": "AP status is down after Cr windows, detail: ap: host3, CR: yyy",
            "tags": {"class": "HW Status", "detail": "AP Down", "device_name": "host3"},
            "hostname": "host3",
            "create_time": 1594944000.0,
            "severity": "warning",
        }

        self.ap1.refresh_from_db()
        mock_send_alert.assert_called_once_with(json.dumps(data))
        self.assertEqual(Device.ALIVE, self.ap1.liveness)
        self.assertEqual(None, self.ap1.liveness_check_start_datetime)
        self.assertEqual(None, self.ap1.cr_start_datetime)
        self.assertEqual(None, self.ap1.cr_end_datetime)
        self.assertEqual(Device.NO_CR, self.ap1.cr_type)

        self.ap2.refresh_from_db()
        self.assertEqual(Device.LOST, self.ap2.liveness)
        self.assertEqual(None, self.ap2.liveness_check_start_datetime)
        self.assertEqual(None, self.ap2.cr_start_datetime)
        self.assertEqual(None, self.ap2.cr_end_datetime)
        self.assertEqual(Device.NO_CR, self.ap2.cr_type)

    @patch("utils.mq.RetryRabbitMQClient.publish")
    def test_handle_expire_check_device(self, mock_send_alert):
        freeze_datetime = datetime(2021, 10, 10)
        with freeze_time(freeze_datetime):
            handle_expire_check_device()
        self.ap3.refresh_from_db()
        data = {
            "status": "1",
            "from": "lighthouse",
            "text": "Lighthouse cannot reach out the ap in 10 minutes after Cr expired, detail: ap: host4, CR: zzz",
            "tags": {
                "class": "Connectivity",
                "detail": "Lighthouse cannot reach out the device",
            },
            "hostname": "host4",
            "create_time": 1633824000.0,
            "severity": "warning",
        }
        mock_send_alert.assert_called_once_with(json.dumps(data))
        self.assertEqual(Device.LOST, self.ap3.liveness)
        self.assertEqual(None, self.ap3.liveness_check_start_datetime)
        self.assertEqual(None, self.ap3.cr_start_datetime)
        self.assertEqual(None, self.ap3.cr_end_datetime)
        self.assertEqual(Device.NO_CR, self.ap3.cr_type)

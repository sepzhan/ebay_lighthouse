# coding:utf-8
__author__ = "cwang14"

import datetime
import json
import os
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from network.models import Device, Model, Module
from network.tasks.misc_tasks import check_expire_time


class SupportExpireDateCheckTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_SupportExpireDateCheck.json")).read())
        Model.objects.create(**cls.test_data_set["device_model"])
        Model.objects.create(**cls.test_data_set["module_model"])

    @patch("network.tasks.misc_tasks.logger")
    def test_expire_device_check(self, mock_logger):
        dev0 = Device.objects.create(**self.test_data_set["devices"][0])
        dev1 = Device.objects.create(**self.test_data_set["devices"][1])
        dev2 = Device.objects.create(**self.test_data_set["devices"][2])

        fake_now = timezone.make_aware(datetime.datetime(2021, 11, 1))
        with freeze_time(fake_now):
            check_expire_time()
        self.assertEqual(3, mock_logger.warning.call_count)
        log_msg = f"[send email for network device support time expire]This device support will be expired after 3 month, details:hostname: {dev2.name}, serial number: {dev2.serial_number}, support date: {dev2.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[0].args[0])
        log_msg = f"[send email for network device support time expire]This device support will be expired after 1 month, details:hostname: {dev1.name}, serial number: {dev1.serial_number}, support date: {dev1.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[1].args[0])
        log_msg = f"[send email for network device support time expire]This device support will be expired in 1 month, details:hostname: {dev0.name}, serial number: {dev0.serial_number}, support date: {dev0.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[2].args[0])

    @patch("network.tasks.misc_tasks.logger")
    def test_expire_device_check_with_different_type(self, mock_logger):
        dev3 = Device.objects.create(**self.test_data_set["devices"][3])
        dev4 = Device.objects.create(**self.test_data_set["devices"][4])
        dev5 = Device.objects.create(**self.test_data_set["devices"][5])

        fake_now = timezone.make_aware(datetime.datetime(2021, 11, 1))
        with freeze_time(fake_now):
            check_expire_time()
        self.assertEqual(3, mock_logger.warning.call_count)
        log_msg = f"[send email for wifi device support time expire]This device support will be expired after 3 month, details:hostname: {dev3.name}, serial number: {dev3.serial_number}, support date: {dev3.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[0].args[0])
        log_msg = f"[send email for load balancer support time expire]This device support will be expired after 3 month, details:hostname: {dev4.name}, serial number: {dev4.serial_number}, support date: {dev4.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[1].args[0])
        log_msg = f"[send email for firewall device support time expire]This device support will be expired after 3 month, details:hostname: {dev5.name}, serial number: {dev5.serial_number}, support date: {dev5.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[2].args[0])

    @patch("network.tasks.misc_tasks.logger")
    def test_module_expire_device_check(self, mock_logger):
        mod0 = Module.objects.create(**self.test_data_set["module"][0])
        mod1 = Module.objects.create(**self.test_data_set["module"][1])
        mod2 = Module.objects.create(**self.test_data_set["module"][2])

        fake_now = timezone.make_aware(datetime.datetime(2021, 11, 1))
        with freeze_time(fake_now):
            check_expire_time()
        self.assertEqual(3, mock_logger.warning.call_count)
        log_msg = f"[send email for module support time expire]This module support will be expired after 3 month, details:hostname: {mod2.name}, serial number: {mod2.serial_number}, support date: {mod2.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[0].args[0])
        log_msg = f"[send email for module support time expire]This module support will be expired after 1 month, details:hostname: {mod1.name}, serial number: {mod1.serial_number}, support date: {mod1.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[1].args[0])
        log_msg = f"[send email for module support time expire]This module support will be expired in 1 month, details:hostname: {mod0.name}, serial number: {mod0.serial_number}, support date: {mod0.support_expire_date}"
        self.assertEqual(log_msg, mock_logger.warning.call_args_list[2].args[0])

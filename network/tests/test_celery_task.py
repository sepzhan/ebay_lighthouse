import json
import os
from datetime import datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from common.simple_objects import ModuleRow
from network.models import Device, DeviceTag, Model, Module
from network.tasks.misc_tasks import (
    auto_retrieve_palo_alto,
    get_auto_retrieve_result,
    update_cr_info_of_device_table,
    update_module_table,
)
from network.tests.data_CeleryTask import devices, tags
from utils.gns_ansible_api import GnsAnsible


class NetworkCeleryTask(TestCase):
    @classmethod
    def setUpTestData(cls):
        Model.objects.create(id=1, pid="1", type="device")
        cls.device_0 = Device.objects.create(**devices[0])
        cls.device_1 = Device.objects.create(**devices[1])
        cls.device_2 = Device.objects.create(**devices[2])
        cls.device_4 = Device.objects.create(**devices[4])  # Palo Alto Firewall, prod
        cls.device_5 = Device.objects.create(**devices[5])  # Palo Alto Firewall, maintain
        cls.device_6 = Device.objects.create(**devices[6])  # vfw, prod
        cls.device_7 = Device.objects.create(**devices[7])  # panlogs Firewall, prod
        cls.device_8 = Device.objects.create(**devices[8])  # Palo Alto Firewall, prod
        cls.device_7.tags.add(DeviceTag.objects.create(**tags[0]))

    @patch("network.tasks.misc_tasks.sync_airwave_device_status")
    def test_update_cr_info_of_ap(self, _):
        ap = Device.objects.create(**devices[3])
        freeze_datetime = datetime(2020, 7, 17)
        with freeze_time(freeze_datetime):
            update_cr_info_of_device_table()
        ap.refresh_from_db()
        self.assertEqual("", ap.cr_number)
        self.assertEqual(Device.PROD, ap.status)
        self.assertEqual(None, ap.cr_start_datetime)
        self.assertEqual(None, ap.cr_end_datetime)
        self.assertEqual("Waiting Check", ap.liveness)
        self.assertEqual(Device.NO_CR, ap.cr_type)

    def test_update_cr_info_of_device_table(self):
        freeze_datetime = datetime(2020, 7, 15)
        with freeze_time(freeze_datetime):
            update_cr_info_of_device_table()

        self.device_0.refresh_from_db()
        self.device_1.refresh_from_db()
        self.device_2.refresh_from_db()

        self.assertEqual("", self.device_0.cr_number)
        self.assertEqual("pre_prod", self.device_0.status)
        self.assertEqual(None, self.device_0.cr_start_datetime)
        self.assertEqual(None, self.device_0.cr_end_datetime)

        self.assertEqual("", self.device_1.cr_number)
        self.assertEqual("prod", self.device_1.status)
        self.assertEqual(None, self.device_1.cr_start_datetime)
        self.assertEqual(None, self.device_1.cr_end_datetime)

        self.assertEqual("xxxxxx", self.device_2.cr_number)
        self.assertEqual(timezone.make_aware(datetime(2020, 7, 12)), self.device_2.cr_start_datetime)
        self.assertEqual(timezone.make_aware(datetime(2020, 7, 16)), self.device_2.cr_end_datetime)

    @patch("utils.gns_ansible_api.GnsAnsible.trigger_auto_retrieve_palo_alto", return_value="xxx")
    @patch("network.tasks.misc_tasks.logger")
    def test_trigger_auto_retrieve_palo_alto(self, mock_log, mock_auto_retrieve):
        r = GnsAnsible.redis
        auto_retrieve_palo_alto()
        self.assertEqual(4, r.llen("task_list"))
        self.assertEqual(4, mock_auto_retrieve.call_count)
        info_log = "We have 4 devices, and we have 4 tasks"
        self.assertEqual(info_log, mock_log.info.call_args_list[0].args[0])

    @patch("utils.gns_ansible_api.GnsAnsible.trigger_auto_retrieve_palo_alto", return_value="xxx")
    @patch(
        "utils.gns_ansible_api.GnsAnsible.get_task_result",
        side_effect=[
            {"state": "PENDING", "result": None, "traceback": None},
            {"state": "PENDING", "result": None, "traceback": None},
            {"state": "PENDING", "result": None, "traceback": None},
            {"state": "PENDING", "result": None, "traceback": None},
        ],
    )
    @patch("network.tasks.misc_tasks.logger")
    @patch("utils.gns_ansible_api.logger")
    def test_get_auto_retrieve_result_pending(
        self, mock_pending_log, mock_log, mock_get_task_result, mock_auto_retrieve
    ):
        r = GnsAnsible.redis
        auto_retrieve_palo_alto()
        self.assertEqual(4, r.llen("task_list"))
        get_auto_retrieve_result()
        self.assertEqual(4, r.llen("task_list"))
        self.assertEqual(4, mock_auto_retrieve.call_count)
        self.assertEqual(4, mock_get_task_result.call_count)
        info_log1 = "We have 4 devices, and we have 4 tasks"
        info_log2 = (
            "device hostname: host8, gns-ansible task: xxx is pending now, please wait a moment, details:\nPENDING"
        )
        info_log3 = (
            "device hostname: lvs-panlogs-001, gns-ansible task: xxx is pending now, please wait a moment, "
            "details:\nPENDING"
        )
        info_log4 = (
            "device hostname: vfw-001, gns-ansible task: xxx is pending now, please wait a moment, details:\nPENDING"
        )
        info_log5 = (
            "device hostname: host4, gns-ansible task: xxx is pending now, please wait a moment, details:\nPENDING"
        )
        self.assertEqual(info_log1, mock_log.info.call_args_list[0].args[0])
        self.assertEqual(info_log2, mock_pending_log.info.call_args_list[0].args[0])
        self.assertEqual(info_log3, mock_pending_log.info.call_args_list[1].args[0])
        self.assertEqual(info_log4, mock_pending_log.info.call_args_list[2].args[0])
        self.assertEqual(info_log5, mock_pending_log.info.call_args_list[3].args[0])

    @patch("utils.gns_ansible_api.GnsAnsible.trigger_auto_retrieve_palo_alto", return_value="xxx")
    @patch(
        "utils.gns_ansible_api.GnsAnsible.get_task_result",
        side_effect=[
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 1
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 2
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 3
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 4
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 5
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 6
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 7
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 8
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 9
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 10
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 11
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 12
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 13
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 14
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 15
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 16
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 17
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 18
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 19
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 20
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 21
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 22
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},  # 23
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
            {"state": "FAILURE", "result": None, "traceback": "log_traceback_xxx"},
        ],
    )
    @patch("network.tasks.misc_tasks.logger")
    @patch("utils.gns_ansible_api.logger")
    def test_get_auto_retrieve_result_failure(
        self, mock_failure_log, mock_log, mock_get_task_result, mock_auto_retrieve
    ):
        r = GnsAnsible.redis
        auto_retrieve_palo_alto()
        self.assertEqual(4, mock_auto_retrieve.call_count)
        device8 = Device.objects.filter(name=self.device_8.name).first()
        device7 = Device.objects.filter(name=self.device_7.name).first()
        device6 = Device.objects.filter(name=self.device_6.name).first()
        device4 = Device.objects.filter(name=self.device_4.name).first()
        for i in range(0, 23):
            self.assertEqual(i, json.loads(r.get(f"retry_count:firewall:{device8.name}").decode("UTF-8")))
            self.assertEqual(i, json.loads(r.get(f"retry_count:firewall:{device7.name}").decode("UTF-8")))
            self.assertEqual(i, json.loads(r.get(f"retry_count:firewall:{device6.name}").decode("UTF-8")))
            self.assertEqual(i, json.loads(r.get(f"retry_count:firewall:{device4.name}").decode("UTF-8")))
            get_auto_retrieve_result()
            warning_log1 = (
                f"device hostname: host8, gns-ansible task: xxx is failure, details:\n"
                f"this is the {i + 1} failure and has been tried {i} times"
            )
            warning_log2 = (
                f"device hostname: lvs-panlogs-001, gns-ansible task: xxx is failure, details:\n"
                f"this is the {i + 1} failure and has been tried {i} times"
            )
            warning_log3 = (
                f"device hostname: vfw-001, gns-ansible task: xxx is failure, details:\n"
                f"this is the {i + 1} failure and has been tried {i} times"
            )
            warning_log4 = (
                f"device hostname: host4, gns-ansible task: xxx is failure, details:\n"
                f"this is the {i + 1} failure and has been tried {i} times"
            )
            if i < 22:
                self.assertEqual(i + 1, json.loads(r.get(f"retry_count:firewall:{device8.name}").decode("UTF-8")))
                self.assertEqual(i + 1, json.loads(r.get(f"retry_count:firewall:{device7.name}").decode("UTF-8")))
                self.assertEqual(i + 1, json.loads(r.get(f"retry_count:firewall:{device6.name}").decode("UTF-8")))
                self.assertEqual(i + 1, json.loads(r.get(f"retry_count:firewall:{device4.name}").decode("UTF-8")))
                self.assertEqual(warning_log1, mock_failure_log.warning.call_args_list[4 * i + 0].args[0])
                self.assertEqual(warning_log2, mock_failure_log.warning.call_args_list[4 * i + 1].args[0])
                self.assertEqual(warning_log3, mock_failure_log.warning.call_args_list[4 * i + 2].args[0])
                self.assertEqual(warning_log4, mock_failure_log.warning.call_args_list[4 * i + 3].args[0])
        self.assertEqual(0, r.llen("task_list"))
        self.assertEqual(4 + 4 * 23, mock_auto_retrieve.call_count)
        self.assertEqual(4 * 23, mock_get_task_result.call_count)
        info_log1 = "We have 4 devices, and we have 4 tasks"
        error_log1 = "device hostname: host8, gns-ansible task: xxx is failure, details:\nlog_traceback_xxx"
        error_log2 = "device hostname: lvs-panlogs-001, gns-ansible task: xxx is failure, details:\nlog_traceback_xxx"
        error_log3 = "device hostname: vfw-001, gns-ansible task: xxx is failure, details:\nlog_traceback_xxx"
        error_log4 = "device hostname: host4, gns-ansible task: xxx is failure, details:\nlog_traceback_xxx"
        self.assertEqual(error_log1, mock_failure_log.error.call_args_list[0].args[0])
        self.assertEqual(error_log2, mock_failure_log.error.call_args_list[1].args[0])
        self.assertEqual(error_log3, mock_failure_log.error.call_args_list[2].args[0])
        self.assertEqual(error_log4, mock_failure_log.error.call_args_list[3].args[0])
        self.assertEqual(info_log1, mock_log.info.call_args_list[0].args[0])

    @patch("utils.gns_ansible_api.GnsAnsible.trigger_auto_retrieve_palo_alto", return_value="xxx")
    @patch(
        "utils.gns_ansible_api.GnsAnsible.get_task_result",
        side_effect=[
            {
                "state": "SUCCESS",
                "result": {
                    "ip-address": "25.25.25.25",
                    "model": "PA-888",
                    "serial": "9999",
                    "sw-version": "0.0.9",
                    "mac-address": "asdfgh",
                },
                "traceback": None,
            },
            {
                "state": "SUCCESS",
                "result": {
                    "ip-address": "80.80.80.80",
                    "model": "1",
                    "serial": "88880000",
                    "sw-version": "0.0.9",
                    "mac-address": "asdfghaa",
                },
                "traceback": None,
            },
            {
                "state": "SUCCESS",
                "result": {
                    "ip-address": "1.0.0.1",
                    "model": "1",
                    "serial": "1029384756",
                    "sw-version": "0.1.1",
                    "mac-address": "asdfghjkl",
                },
                "traceback": None,
            },
            {
                "state": "SUCCESS",
                "result": {
                    "ip-address": "10.10.10.10",
                    "model": "1",
                    "serial": "12345678",
                    "sw-version": "0.1.9",
                    "mac-address": "zxcvbnm",
                },
                "traceback": None,
            },
        ],
    )
    @patch("network.tasks.misc_tasks.logger")
    @patch("utils.gns_ansible_api.logger")
    def test_get_auto_retrieve_result_success(
        self, mock_success_log, mock_log, mock_get_task_result, mock_auto_retrieve
    ):
        r = GnsAnsible.redis
        auto_retrieve_palo_alto()
        self.assertEqual(4, mock_auto_retrieve.call_count)
        get_auto_retrieve_result()
        device8 = Device.objects.filter(name=self.device_8.name).first()
        device7_prod = Device.objects.filter(name=self.device_7.name, status=Device.PROD).first()
        device7_decom = Device.objects.filter(name=self.device_7.name, status=Device.DECOM).first()
        device6_prod = Device.objects.filter(name=self.device_6.name, status=Device.PROD).first()
        device6_decom = Device.objects.filter(name=self.device_6.name, status=Device.DECOM).first()
        device4_prod = Device.objects.filter(name=self.device_4.name, status=Device.PROD).first()
        device4_decom = Device.objects.filter(name=self.device_4.name, status=Device.DECOM).first()
        model2 = Model.objects.filter(pid="PA-888", type="device").first()
        self.assertEqual("host8", device8.name)
        self.assertEqual("25.25.25.25", device8.mgmt_ip)
        self.assertEqual(model2.pid, device8.device_model.pid)
        self.assertEqual(model2.id, device8.device_model.id)
        self.assertEqual("9999", device8.serial_number)
        self.assertEqual("0.0.9", device8.firmware_version)
        self.assertEqual("asdfgh", device8.mgmt_mac)
        self.assertEqual([{"x": "xxx"}], device8.licenses)
        self.assertEqual("lvs-panlogs-001", device7_prod.name)
        self.assertEqual("80.80.80.80", device7_prod.mgmt_ip)
        self.assertEqual(1, device7_prod.device_model.id)
        self.assertEqual("88880000", device7_prod.serial_number)
        self.assertEqual("8888", device7_decom.serial_number)
        self.assertEqual("0.0.9", device7_prod.firmware_version)
        self.assertEqual("asdfghaa", device7_prod.mgmt_mac)
        self.assertEqual("PanLog", device7_prod.tags.all()[0].name)
        self.assertEqual("PanLog", device7_decom.tags.all()[0].name)
        self.assertEqual("vfw-001", device6_prod.name)
        self.assertEqual("1.0.0.1", device6_prod.mgmt_ip)
        self.assertEqual(1, device6_prod.device_model.id)
        self.assertEqual("1029384756", device6_prod.serial_number)
        self.assertEqual("7777", device6_decom.serial_number)
        self.assertEqual("0.1.1", device6_prod.firmware_version)
        self.assertEqual("asdfghjkl", device6_prod.mgmt_mac)
        self.assertEqual("host4", device4_prod.name)
        self.assertEqual("10.10.10.10", device4_prod.mgmt_ip)
        self.assertEqual(1, device4_prod.device_model.id)
        self.assertEqual("12345678", device4_prod.serial_number)
        self.assertEqual("5555", device4_decom.serial_number)
        self.assertEqual("0.1.9", device4_prod.firmware_version)
        self.assertEqual("zxcvbnm", device4_prod.mgmt_mac)
        self.assertEqual([{"a": "aa"}], device4_prod.licenses)
        self.assertEqual(0, r.llen("task_list"))
        self.assertEqual(4, mock_get_task_result.call_count)
        info_log = "We have 4 devices, and we have 4 tasks"
        info_log1 = "create a model: PA-888"
        info_log2 = (
            "device hostname: host8, gns-ansible task: xxx has auto retrieve successfully, "
            "operation: update device info, details:\n"
            "mgmt_ip: 25.25.25.25, device_model: PA-888, serial_number: 9999, firmware_version: 0.0.9, mgmt_mac: asdfgh"
        )
        info_log3 = "device: lvs-panlogs-001 has been decom, then a device with the same name will be created"
        info_log4 = (
            "device hostname: lvs-panlogs-001, gns-ansible task: xxx has auto retrieve successfully, "
            "operation: create new device, details:\n"
            "mgmt_ip: 80.80.80.80, device_model: 1, serial_number: 88880000, firmware_version: 0.0.9, mgmt_mac: asdfghaa"
        )
        info_log5 = "device: vfw-001 has been decom, then a device with the same name will be created"
        info_log6 = (
            "device hostname: vfw-001, gns-ansible task: xxx has auto retrieve successfully, "
            "operation: create new device, details:\n"
            "mgmt_ip: 1.0.0.1, device_model: 1, serial_number: 1029384756, firmware_version: 0.1.1, mgmt_mac: asdfghjkl"
        )
        info_log7 = "device: host4 has been decom, then a device with the same name will be created"
        info_log8 = (
            "device hostname: host4, gns-ansible task: xxx has auto retrieve successfully, "
            "operation: create new device, details:\n"
            "mgmt_ip: 10.10.10.10, device_model: 1, serial_number: 12345678, firmware_version: 0.1.9, mgmt_mac: zxcvbnm"
        )
        self.assertEqual(info_log, mock_log.info.call_args_list[0].args[0])
        self.assertEqual(info_log1, mock_success_log.info.call_args_list[0].args[0])
        self.assertEqual(info_log2, mock_success_log.info.call_args_list[1].args[0])
        self.assertEqual(info_log3, mock_success_log.info.call_args_list[2].args[0])
        self.assertEqual(info_log4, mock_success_log.info.call_args_list[3].args[0])
        self.assertEqual(info_log5, mock_success_log.info.call_args_list[4].args[0])
        self.assertEqual(info_log6, mock_success_log.info.call_args_list[5].args[0])
        self.assertEqual(info_log7, mock_success_log.info.call_args_list[6].args[0])
        self.assertEqual(info_log8, mock_success_log.info.call_args_list[7].args[0])


class UpdateModuleTableTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_UpdateModuleTable.json")).read())
        Model.objects.create(id=1, pid="1", type="device")
        for d in cls.test_data_set["preparation"]:
            Device.objects.create(**d)

    @patch("network.tasks.misc_tasks.fetch_module_table")
    def test_update_module_table(self, mock):
        mock.side_effect = [
            [
                ModuleRow("aac1-wr02", "name1", "PID1", "SN1"),
                ModuleRow("aac1-wr02", "name2", "PID1", "SN2"),
                ModuleRow("aac1-wr02", "name3", "PID2", "SN3"),
                ModuleRow("aar1-wr02", "name1", "PID1", "SN4"),
            ],
            [ModuleRow("aac1-wr02", "name1", "PID1", "SN1")],
            [ModuleRow("aac1-wr02", "name2", "PID1", "SN2")],
        ]

        fake_now = "2020-01-01T00:00:00+00:00"
        with freeze_time(fake_now):
            update_module_table()

        self.assertEqual(2, Module.objects.filter(model__pid="PID1", model__type=Model.MODULE).count())
        self.assertEqual(1, Module.objects.filter(model__pid="PID2", model__type=Model.MODULE).count())
        self.assertEqual(0, Module.objects.filter(model__pid="1", model__type=Model.DEVICE).count())

        self.assertEqual(3, Module.objects.count())
        self.assertEqual(3, Module.objects.filter(is_missing=False).count())
        fake_now = "2020-01-01T01:00:00+00:00"
        with freeze_time(fake_now):
            update_module_table()
        self.assertEqual(1, Module.objects.filter(is_missing=False).count())
        self.assertFalse(Module.objects.get(serial_number="SN1").is_missing)
        self.assertTrue(Module.objects.get(serial_number="SN2").is_missing)
        self.assertTrue(Module.objects.get(serial_number="SN3").is_missing)
        fake_now = "2020-01-01T02:00:00+00:00"
        with freeze_time(fake_now):
            update_module_table()
        self.assertEqual(1, Module.objects.filter(is_missing=False).count())
        self.assertFalse(Module.objects.get(serial_number="SN2").is_missing)
        self.assertTrue(Module.objects.get(serial_number="SN1").is_missing)
        self.assertTrue(Module.objects.get(serial_number="SN3").is_missing)

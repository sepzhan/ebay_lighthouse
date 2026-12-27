import datetime
import json
import os
from unittest.mock import patch

from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time
from gns_api.exception import CrNumberIsNotCorrect
from requests import HTTPError

import lighthouse.const
from common.const import VALID_TOGETHER_EXIST_ERROR
from network.models import Device, DeviceOperationHistory, Location, Model, Module
from network.tasks.misc_tasks import sync_device_module_status
from network.utils.operation_record import record_device_operation
from utils.aruba_api import sync_status


class DeviceQueryTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.baseurl = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device/"
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_DeviceQuery.json")).read())
        devices = data["devices"]
        locations = data["locations"]
        module = data["modules"]
        Model.objects.create(id=1, pid="1")
        Location.objects.create(**locations[0])
        Location.objects.create(**locations[1])
        Model.objects.create(id=2, pid="2", type="device")
        cls.device0 = Device.objects.create(**devices[0])
        cls.device1 = Device.objects.create(**devices[1])
        cls.device2 = Device.objects.create(**devices[2])
        device_3 = devices[3]
        device_3["cr_end_datetime"] = timezone.make_aware(datetime.datetime(2020, 2, 8))
        device_3["cr_start_datetime"] = timezone.make_aware(datetime.datetime(2020, 2, 9))
        cls.device3 = Device.objects.create(**device_3)
        cls.device4 = Device.objects.create(**devices[4])
        cls.device5 = Device.objects.create(**devices[5])
        module_0 = module[0]
        module_0["device_id"] = cls.device4.id
        cls.module0 = Module.objects.create(**module_0)
        module_1 = module[1]
        module_1["device_id"] = cls.device4.id
        cls.module1 = Module.objects.create(**module_1)

    def test_change_device_status_prod_to_maintain(self):
        body = {"status": Device.MAINTAIN, "cr_number": "xxxx", "cr_end_datetime": "2020-05-18T07:00:00.000+00:00"}
        fake_now = timezone.make_aware(datetime.datetime(2020, 5, 17))
        with freeze_time(fake_now):
            response = self.client.patch(f"{self.baseurl}2/", data=json.dumps(body), content_type="application/json")
        device = Device.objects.get(id=2)
        self.assertEqual(200, response.status_code)
        self.assertEqual("xxxx", device.cr_number)
        self.assertEqual(datetime.datetime.fromisoformat("2020-05-18T07:00:00.000+00:00"), device.cr_end_datetime)

    def test_change_device_status_prod_to_maintain_without_cr_info(self):
        body = {"status": Device.MAINTAIN}
        response = self.client.patch(f"{self.baseurl}2/", data=json.dumps(body), content_type="application/json")
        self.assertEqual(400, response.status_code)
        self.assertEqual(VALID_TOGETHER_EXIST_ERROR, response.data.get("error"))
        self.assertListEqual(["cr_number", "cr_end_datetime"], response.data["detail"]["fields"])

    @patch(
        "utils.snow.SNowHandler.get_start_and_end_datetime_by_cr",
        return_value=("2020-05-17 07:00:00", "2020-05-18 07:00:00"),
    )
    def test_get_cr_datetime(self, mock_get_start_and_end_datetime_by_cr):
        response = self.client.get(f"{self.baseurl}cr_datetime/?cr_number=xxxx")
        mock_get_start_and_end_datetime_by_cr.assert_called_once_with("xxxx")
        self.assertEqual(200, response.status_code)
        data = response.data
        self.assertEqual("2020-05-18 07:00:00", data["cr_end_datetime"])

    @patch(
        "utils.snow.SNowHandler.get_start_and_end_datetime_by_cr",
        side_effect=HTTPError("server is disconnection", response=""),
    )
    def test_get_cr_datetime_with_HTTPError(self, mock_get_start_and_end_datetime_by_cr):
        response = self.client.get(f"{self.baseurl}cr_datetime/?cr_number=xxxx")
        mock_get_start_and_end_datetime_by_cr.assert_called_once_with("xxxx")
        self.assertEqual(500, response.status_code)

    @patch("utils.snow.SNowHandler.get_start_and_end_datetime_by_cr", side_effect=CrNumberIsNotCorrect())
    def test_get_cr_datetime_with_CrNumberIsNotCorrect(self, mock_get_start_and_end_datetime_by_cr):
        response = self.client.get(f"{self.baseurl}cr_datetime/?cr_number=xxxx")
        mock_get_start_and_end_datetime_by_cr.assert_called_once_with("xxxx")
        self.assertEqual(400, response.status_code)

    def test_get_firmware_version(self):
        response = self.client.get(f"{self.baseurl}firmware_version/")
        self.assertEqual(response.data, ["version_1", "version_2"])

    def test_get_firmware_version_with_filter(self):
        response = self.client.get(f"{self.baseurl}firmware_version/?status=maintain")
        self.assertEqual(response.data, ["version_2"])

    def test_get_id_name_mapping(self):
        response = self.client.get(f"{self.baseurl}id_name_mapping/?status=prod")
        mapping = response.data
        self.assertEqual(4, len(response.data))
        self.assertEqual({2, 3, 5, 6}, set([item["id"] for item in mapping]))
        self.assertEqual({"host2", "host3", "host5", "host6"}, set([item["device_name"] for item in mapping]))

    def test_change_device_status_maintain_to_prod(self):
        body = {"status": Device.PROD, "cr_number": "xxxx", "cr_end_datetime": "2020-05-18T07:00:00.000+00:00"}
        fake_now = timezone.make_aware(datetime.datetime(2020, 5, 17))
        with freeze_time(fake_now):
            response = self.client.patch(f"{self.baseurl}4/", data=json.dumps(body), content_type="application/json")
        device = Device.objects.get(id=4)
        self.assertEqual(200, response.status_code)
        self.assertEqual("", device.cr_number)
        self.assertEqual(None, response.data["cr_start_datetime"])
        self.assertEqual(None, response.data["cr_end_datetime"])

    def test_delete_device(self):
        is_module_exists = Module.objects.filter(device_id=self.device4.id).exists()
        is_device_exists = Device.objects.filter(id=self.device4.id).exists()
        self.assertEqual(True, is_module_exists)
        self.assertEqual(True, is_device_exists)
        response = self.client.delete(f"{self.baseurl}{self.device4.id}/")
        self.assertEqual(204, response.status_code)
        is_module_exists = Module.objects.filter(device_id=self.device4.id).exists()
        is_device_exists = Device.objects.filter(id=self.device4.id).exists()
        self.assertEqual(False, is_module_exists)
        self.assertEqual(False, is_device_exists)

    def test_update_device(self):
        modules = Module.objects.filter(device_id=self.device4.id).all()
        device = Device.objects.filter(id=self.device4.id).first()
        for module in modules:
            self.assertEqual("pre_prod", module.status)
        self.assertEqual("prod", device.status)
        sync_device_module_status()
        modules = Module.objects.filter(device_id=self.device4.id).all()
        device = Device.objects.filter(id=self.device4.id).first()
        for module in modules:
            self.assertEqual("prod", module.status)
        self.assertEqual("prod", device.status)

    def test_device_operation_history(self):
        device = Device.objects.filter(id=self.device5.id).first()
        record_device_operation(device.id, device.name, device.serial_number, DeviceOperationHistory.M2M_CHANGE, "xxx")
        record = DeviceOperationHistory.objects.filter(dev_name=device.name).last()
        self.assertEqual(device.name, record.dev_name)
        self.assertEqual(device.serial_number, record.serial_number)
        self.assertEqual(DeviceOperationHistory.M2M_CHANGE, record.M2M_CHANGE)
        self.assertEqual("xxx", record.operation_history)


class AirwaveDeviceUpdateTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.baseurl = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device/"
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_DeviceQuery.json")).read())
        Model.objects.create(id=2, pid="2", type="device")
        locations = data["locations"]
        Location.objects.create(**locations[0])
        devices = data["airewave_devices"]
        cls.dev0 = Device.objects.create(**devices[0])
        cls.dev1 = Device.objects.create(**devices[1])
        cls.dev2 = Device.objects.create(**devices[2])

    @patch("network.serializers.app.send_task")
    def test_update_airwave_dev_prod_to_decom(self, mock_send_task):
        body = {"status": Device.MAINTAIN, "cr_number": "xxxx", "cr_end_datetime": "2020-05-18T07:00:00.000+00:00"}
        fake_now = timezone.make_aware(datetime.datetime(2020, 5, 17))
        with freeze_time(fake_now):
            response = self.client.patch(
                f"{self.baseurl}{self.dev1.id}/", data=json.dumps(body), content_type="application/json"
            )
        self.assertEqual(200, response.status_code)
        self.dev1.refresh_from_db()
        self.assertEqual(Device.MAINTAIN, self.dev1.status)
        mock_send_task.assert_called_once()
        mock_send_task.assert_called_once_with(
            "network.tasks.misc_tasks.sync_airwave_device_status",
            kwargs={
                "device_name": self.dev1.name,
                "device_region": self.dev1.location.region,
                "serial_number": self.dev1.serial_number,
                "is_maintain": True,
            },
        )

    @patch("network.serializers.app.send_task")
    def test_update_airwave_dev_decom_to_prod(self, mock_send_task):
        body = {"status": Device.PROD}
        response = self.client.patch(
            f"{self.baseurl}{self.dev0.id}/", data=json.dumps(body), content_type="application/json"
        )
        self.assertEqual(200, response.status_code)
        self.dev0.refresh_from_db()
        self.assertEqual(Device.PROD, self.dev0.status)
        mock_send_task.assert_called_once()
        mock_send_task.assert_called_once_with(
            "network.tasks.misc_tasks.sync_airwave_device_status",
            kwargs={
                "device_name": self.dev0.name,
                "device_region": self.dev0.location.region,
                "serial_number": self.dev0.serial_number,
                "is_maintain": False,
            },
        )

    @patch("utils.ssh.RemoteClient.connect")
    @patch("utils.ssh.RemoteClient.execute_commands")
    def test_sync_airwave_status(self, mock_ssh_execute_commands, mock_ssh_connect):
        sync_status(self.dev0.name, self.dev0.location.region, self.dev0.serial_number, is_maintain=False)
        mock_ssh_connect.assert_called_once()
        mock_ssh_execute_commands.assert_called_once_with(
            [settings.AIRWAVE_DB_UPDATE_CMD.format(is_maintain=0, serial_number=self.dev0.serial_number)]
        )

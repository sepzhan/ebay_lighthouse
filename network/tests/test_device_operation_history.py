import datetime
import json

from django.db.models import F
from django.test import TestCase, override_settings
from django.utils import timezone
from drf_extension.tool import filter_test_helper, sorter_test_helper
from freezegun import freeze_time

import lighthouse.const
from common.middleware import get_current_user
from network.models import Device, DeviceOperationHistory, Model
from network.utils.exception import NotAllowFInUpdateDevice


@override_settings(DEBUG=True)
class DeviceOperationHistoryTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device-operation-history/"
        cls.baseurl = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device/"
        cls.model_0 = Model.objects.create(id=1, pid=1, type="device")

    def test_add_device(self):
        body = {
            "name": "test1",
            "dev_class": "Aruba WLC",
            "mgmt_ip": "1.1.1.1",
            "device_model": "1",
            "serial_number": "xxx",
        }
        with freeze_time(timezone.make_aware(datetime.datetime(2020, 5, 10))):
            response = self.client.post(
                f"{self.baseurl}", data=json.dumps(body), content_type="application/json", **{"HTTP_USER": "Jim0"}
            )
        device = Device.objects.first()
        self.assertEqual(201, response.status_code)
        self.assertEqual("test1", device.name)
        qs = DeviceOperationHistory.objects.filter(dev_name="test1")
        self.assertEqual(True, qs.exists())
        obj = qs.first()
        self.assertEqual("Jim0", obj.user)
        self.assertEqual("test1", obj.dev_name)
        self.assertEqual("xxx", obj.serial_number)
        self.assertEqual(DeviceOperationHistory.ADD, obj.operation)

    def test_add_device_without_user(self):
        body = {
            "name": "test1",
            "dev_class": "Aruba WLC",
            "mgmt_ip": "1.1.1.1",
            "device_model": "1",
            "serial_number": "xxx",
        }
        response = self.client.post(f"{self.baseurl}", data=json.dumps(body), content_type="application/json")
        device = Device.objects.first()
        self.assertEqual(201, response.status_code)
        self.assertEqual("test1", device.name)
        qs = DeviceOperationHistory.objects.filter(dev_name="test1")
        self.assertEqual(True, qs.exists())
        obj = qs.first()
        self.assertEqual("Unknown User", obj.user)

    def test_get_user_without_request(self):
        user = get_current_user()
        self.assertEqual(lighthouse.const.PROJECT_NAME, user)

    def test_update_device(self):
        with freeze_time(timezone.make_aware(datetime.datetime(2020, 5, 10))):
            Device.objects.create(
                id=1,
                name="test2",
                dev_class="Aruba WLC",
                mgmt_ip="1.1.1.1",
                device_model=self.model_0,
                serial_number="xxx",
                cr_number="xxx",
                cr_start_datetime=timezone.now(),
                cr_end_datetime=timezone.now(),
            )
            body = {"name": "test3"}

            response = self.client.patch(
                f"{self.baseurl}1/", data=json.dumps(body), content_type="application/json", **{"HTTP_USER": "Jim1"}
            )
        device = Device.objects.first()
        self.assertEqual(200, response.status_code)
        self.assertEqual("test3", device.name)
        qs = DeviceOperationHistory.objects.filter(dev_name="test2")
        self.assertEqual(True, qs.exists())
        self.assertEqual(2, qs.count())
        obj = qs.last()
        self.assertEqual("Jim1", obj.user)
        self.assertEqual("test2", obj.dev_name)
        self.assertEqual("xxx", obj.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, obj.operation)

    def test_delete_device(self):
        with freeze_time(timezone.make_aware(datetime.datetime(2020, 5, 10))):
            device = Device.objects.create(
                id=1,
                name="test3",
                dev_class="Aruba WLC",
                mgmt_ip="1.1.1.1",
                device_model=self.model_0,
                serial_number="xxx",
            )
            response = self.client.delete(f"{self.baseurl}1/", content_type="application/json", **{"HTTP_USER": "Jim2"})
        self.assertEqual(204, response.status_code)
        self.assertEqual(0, Device.objects.count())
        qs = DeviceOperationHistory.objects.filter(dev_name="test3")
        self.assertEqual(True, qs.exists())
        self.assertEqual(2, qs.count())
        obj = qs.last()
        self.assertEqual("Jim2", obj.user)
        self.assertEqual("test3", obj.dev_name)
        self.assertEqual("xxx", obj.serial_number)
        self.assertEqual(DeviceOperationHistory.DELETE, obj.operation)

    def test_filter(self):
        filter = {
            "created_at": {"gte": "2020-11-11 00:00:00+00:00", "lte": "2020-11-11 00:00:00+00:00"},
            "dev_id": {"contains": "1", "exact": "1", "in": "1,2"},
            "dev_name": {"contains": "xx", "exact": "xx", "in": "xx", "icontains": "xx"},
            "serial_number": {"contains": "xx", "exact": "xx", "in": "xx", "icontains": "xx"},
            "operation": {"contains": "xx", "exact": "Add", "in": "xx", "icontains": "xx"},
            "user": {"contains": "xx", "exact": "xx", "in": "xx", "icontains": "xx"},
        }
        filter_test_helper(self, filter)

    def test_sorter(self):
        fields = ["dev_id", "dev_name", "serial_number", "operation", "operation_history", "user"]
        sorter_test_helper(self, fields)

    def test_device_filter_update(self):
        dev1 = Device.objects.create(
            **{
                "name": "test1",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "1.1.1.1",
                "device_model": self.model_0,
                "serial_number": "xxx",
            }
        )
        dev2 = Device.objects.create(
            **{
                "name": "test2",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "2.2.2.2",
                "device_model": self.model_0,
                "serial_number": "yyy",
            }
        )
        Device.objects.filter(dev_class="Aruba WLC").update(liveness=Device.CHECKING)
        dev1_records = DeviceOperationHistory.objects.filter(dev_id=dev1.id, operation=DeviceOperationHistory.UPDATE)
        self.assertEqual(1, dev1_records.count())
        dev1_record = dev1_records.first()
        self.assertEqual("test1", dev1_record.dev_name)
        self.assertEqual("xxx", dev1_record.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, dev1_record.operation)
        self.assertEqual(lighthouse.const.PROJECT_NAME, dev1_record.user)
        dev1_operation_history = json.loads(dev1_record.operation_history)
        for old_k, old_v in dev1_operation_history["old"].items():
            self.assertIsNotNone(dev1_operation_history["new"].get(old_k))
            new_v = dev1_operation_history["new"].get(old_k)
            if old_k == "liveness":
                self.assertEqual(Device.UNKNOWN, old_v)
                self.assertEqual(Device.CHECKING, new_v)
                continue
            self.assertEqual(
                old_v,
                new_v,
                msg=f"field value of `operation_history` should not be updated, "
                f"field name: {old_k}, old value: {old_v}, new value: {new_v}",
            )

        dev2_records = DeviceOperationHistory.objects.filter(dev_id=dev2.id, operation=DeviceOperationHistory.UPDATE)
        self.assertEqual(1, dev2_records.count())
        dev2_record = dev2_records.first()
        self.assertEqual("test2", dev2_record.dev_name)
        self.assertEqual("yyy", dev2_record.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, dev2_record.operation)
        self.assertEqual(lighthouse.const.PROJECT_NAME, dev2_record.user)
        dev2_operation_history = json.loads(dev2_record.operation_history)
        for old_k, old_v in dev2_operation_history["old"].items():
            self.assertIsNotNone(dev2_operation_history["new"].get(old_k))
            new_v = dev2_operation_history["new"].get(old_k)
            if old_k == "liveness":
                self.assertEqual(Device.UNKNOWN, old_v)
                self.assertEqual(Device.CHECKING, new_v)
                continue
            self.assertEqual(
                old_v,
                new_v,
                msg=f"field value of `operation_history` should not be updated, "
                f"field name: {old_k}, old value: {old_v}, new value: {new_v}",
            )

    def test_device_filter_update_by_using_F(self):
        Device.objects.create(
            **{
                "name": "test1",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "1.1.1.1",
                "device_model": self.model_0,
                "serial_number": "xxx",
                "wlc_connected_ap_num": 0,
            }
        )
        Device.objects.create(
            **{
                "name": "test2",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "2.2.2.2",
                "device_model": self.model_0,
                "serial_number": "yyy",
                "wlc_connected_ap_num": 1,
            }
        )
        with self.assertRaises(NotAllowFInUpdateDevice):
            Device.objects.filter(dev_class="Aruba WLC").update(wlc_connected_ap_num=F("wlc_connected_ap_num") + 1)

        dev_1 = Device.objects.filter(dev_class="Aruba WLC", name="test1").first()
        self.assertEqual(0, dev_1.wlc_connected_ap_num)

        dev_2 = Device.objects.filter(dev_class="Aruba WLC", name="test2").first()
        self.assertEqual(1, dev_2.wlc_connected_ap_num)

    def test_device_bulk_update_when_change_are_same(self):
        dev1 = Device.objects.create(
            **{
                "name": "test1",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "1.1.1.1",
                "device_model": self.model_0,
                "serial_number": "xxx",
            }
        )
        dev2 = Device.objects.create(
            **{
                "name": "test2",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "2.2.2.2",
                "device_model": self.model_0,
                "serial_number": "yyy",
            }
        )
        print("----" * 80)
        devs = []
        for dev in Device.objects.filter(dev_class="Aruba WLC"):
            dev.liveness = Device.CHECKING
            devs.append(dev)
        Device.objects.bulk_update(devs, fields=["name", "liveness"])
        dev1_records = DeviceOperationHistory.objects.filter(dev_id=dev1.id, operation=DeviceOperationHistory.UPDATE)
        self.assertEqual(1, dev1_records.count())
        dev1_record = dev1_records.first()
        self.assertEqual("test1", dev1_record.dev_name)
        self.assertEqual("xxx", dev1_record.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, dev1_record.operation)
        self.assertEqual(lighthouse.const.PROJECT_NAME, dev1_record.user)
        dev1_operation_history = json.loads(dev1_record.operation_history)
        for old_k, old_v in dev1_operation_history["old"].items():
            self.assertIsNotNone(dev1_operation_history["new"].get(old_k))
            new_v = dev1_operation_history["new"].get(old_k)
            if old_k == "liveness":
                self.assertEqual(Device.UNKNOWN, old_v)
                self.assertEqual(Device.CHECKING, new_v)
                continue
            self.assertEqual(
                old_v,
                new_v,
                msg=f"field value of `operation_history` should not be updated, "
                f"field name: {old_k}, old value: {old_v}, new value: {new_v}",
            )

        dev2_records = DeviceOperationHistory.objects.filter(dev_id=dev2.id, operation=DeviceOperationHistory.UPDATE)
        self.assertEqual(1, dev2_records.count())
        dev2_record = dev2_records.first()
        self.assertEqual("test2", dev2_record.dev_name)
        self.assertEqual("yyy", dev2_record.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, dev2_record.operation)
        self.assertEqual(lighthouse.const.PROJECT_NAME, dev2_record.user)
        dev2_operation_history = json.loads(dev2_record.operation_history)
        for old_k, old_v in dev2_operation_history["old"].items():
            self.assertIsNotNone(dev2_operation_history["new"].get(old_k))
            new_v = dev2_operation_history["new"].get(old_k)
            if old_k == "liveness":
                self.assertEqual(Device.UNKNOWN, old_v)
                self.assertEqual(Device.CHECKING, new_v)
                continue
            self.assertEqual(
                old_v,
                new_v,
                msg=f"field value of `operation_history` should not be updated, "
                f"field name: {old_k}, old value: {old_v}, new value: {new_v}",
            )

    def test_device_bulk_update_when_change_are_not_same(self):
        dev1 = Device.objects.create(
            **{
                "name": "test1",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "1.1.1.1",
                "device_model": self.model_0,
                "serial_number": "xxx",
            }
        )
        dev2 = Device.objects.create(
            **{
                "name": "test2",
                "dev_class": "Aruba WLC",
                "mgmt_ip": "2.2.2.2",
                "device_model": self.model_0,
                "serial_number": "yyy",
            }
        )
        devs = []
        for dev in Device.objects.filter(dev_class="Aruba WLC"):
            if dev.mgmt_ip == "2.2.2.2":
                dev.name = "test3"
            else:
                dev.liveness = Device.CHECKING
            devs.append(dev)
        Device.objects.bulk_update(devs, fields=["name", "liveness"])
        dev1_records = DeviceOperationHistory.objects.filter(dev_id=dev1.id, operation=DeviceOperationHistory.UPDATE)
        self.assertEqual(1, dev1_records.count())
        dev1_record = dev1_records.first()
        self.assertEqual("test1", dev1_record.dev_name)
        self.assertEqual("xxx", dev1_record.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, dev1_record.operation)
        self.assertEqual(lighthouse.const.PROJECT_NAME, dev1_record.user)
        dev1_operation_history = json.loads(dev1_record.operation_history)
        for old_k, old_v in dev1_operation_history["old"].items():
            self.assertIsNotNone(dev1_operation_history["new"].get(old_k))
            new_v = dev1_operation_history["new"].get(old_k)
            if old_k == "liveness":
                self.assertEqual(Device.UNKNOWN, old_v)
                self.assertEqual(Device.CHECKING, new_v)
                continue
            self.assertEqual(
                old_v,
                new_v,
                msg=f"field value of `operation_history` should not be updated, "
                f"field name: {old_k}, old value: {old_v}, new value: {new_v}",
            )

        dev2_records = DeviceOperationHistory.objects.filter(dev_id=dev2.id, operation=DeviceOperationHistory.UPDATE)
        self.assertEqual(1, dev2_records.count())
        dev2_record = dev2_records.first()
        self.assertEqual("test3", dev2_record.dev_name)
        self.assertEqual("yyy", dev2_record.serial_number)
        self.assertEqual(DeviceOperationHistory.UPDATE, dev2_record.operation)
        self.assertEqual(lighthouse.const.PROJECT_NAME, dev2_record.user)
        dev2_operation_history = json.loads(dev2_record.operation_history)
        for old_k, old_v in dev2_operation_history["old"].items():
            self.assertIsNotNone(dev2_operation_history["new"].get(old_k))
            new_v = dev2_operation_history["new"].get(old_k)
            if old_k == "name":
                self.assertEqual("test2", old_v)
                self.assertEqual("test3", new_v)
                continue
            self.assertEqual(
                old_v,
                new_v,
                msg=f"field value of `operation_history` should not be updated, "
                f"field name: {old_k}, old value: {old_v}, new value: {new_v}",
            )

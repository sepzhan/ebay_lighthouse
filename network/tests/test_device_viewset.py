import datetime
import json
import os

from django.test import TestCase
from django.utils import timezone
from drf_extension.tool import filter_test_helper, sorter_test_helper
from freezegun import freeze_time

import lighthouse.const
from network.models import Device, DeviceTag, Location, Model


class DeviceViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_DeviceViewSet.json")).read())
        tag_obj = DeviceTag.objects.create(**cls.test_data_set["preparation"]["tag"])
        for d in cls.test_data_set["preparation"]["location"].values():
            Location.objects.create(**d)
        Model.objects.create(**cls.test_data_set["preparation"]["model"])
        for d in cls.test_data_set["preparation"]["device"].values():
            obj = Device.objects.create(**d)
            obj.tags.add(tag_obj)

    def test_general(self):
        data_set = self.test_data_set["general"]
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], len(data_set))
        result = body["results"][0]
        expect_data = None
        for d in data_set:
            if d["id"] == result["id"]:
                expect_data = d
                break
        for k, v in expect_data.items():
            self.assertEqual(v, result[k], msg=k)

    def test_filter(self):
        filter_test_helper(self, self.test_data_set["filter"])

    def test_sorter(self):
        fields = [
            "id",
            "created_at",
            "last_updated",
            "location",
            "dev_class",
            "name",
            "snmp_version",
            "mgmt_ip",
            "status",
            "cr_number",
            "description",
            "serial_number",
            "vendor",
            "firmware_version",
            "mgmt_mac",
            "licenses",
            "cr_start_datetime",
            "cr_end_datetime",
            "location__network_code",
            "location__region",
            "support_expire_date",
            "ethernet_mac",
            "wifi_mac",
            "device_model__pid",
        ]
        sorter_test_helper(self, fields)

    def test_device_name_unique(self):
        data = self.test_data_set["multiple_decom_devices"]
        self.client.post(self.base_url, data=json.dumps(data[0]), content_type="application/json")
        resp = self.client.post(self.base_url, data=json.dumps(data[1]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(name=data[0]["name"]).count(), 2)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.DECOM).count(), 1)

        resp = self.client.post(self.base_url, data=json.dumps(data[2]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(name=data[0]["name"]).count(), 3)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.DECOM).count(), 2)

        resp = self.client.post(self.base_url, data=json.dumps(data[3]), content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Device.objects.filter(name=data[0]["name"]).count(), 3)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.DECOM).count(), 2)
        resp = self.client.post(self.base_url, data=json.dumps(data[4]), content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Device.objects.filter(name=data[0]["name"]).count(), 3)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.DECOM).count(), 2)
        resp = self.client.post(self.base_url, data=json.dumps(data[5]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(name=data[0]["name"]).count(), 4)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.DECOM).count(), 2)
        self.assertEqual(Device.objects.filter(name=data[0]["name"], status=Device.DISPOSE).count(), 1)

    def test_serial_number_unique(self):
        data = self.test_data_set["serial_number_unique"]
        resp = self.client.post(self.base_url, data=json.dumps(data[0]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(serial_number=data[0]["serial_number"]).count(), 1)
        self.assertEqual(Device.objects.filter(serial_number=data[0]["serial_number"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(serial_number=data[0]["serial_number"], status=Device.DECOM).count(), 0)
        resp = self.client.post(self.base_url, data=json.dumps(data[1]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(serial_number=data[1]["serial_number"]).count(), 1)
        self.assertEqual(Device.objects.filter(serial_number=data[1]["serial_number"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(serial_number=data[1]["serial_number"], status=Device.DECOM).count(), 0)
        resp = self.client.post(self.base_url, data=json.dumps(data[2]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(serial_number="").count(), 2)
        self.assertEqual(Device.objects.filter(serial_number="", status=Device.PROD).count(), 2)
        self.assertEqual(Device.objects.filter(serial_number="", status=Device.DECOM).count(), 0)
        resp = self.client.patch(
            f'{self.base_url}{resp.json()["id"]}/',
            data=json.dumps({"serial_number": "XXXFFFYYY"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 400)
        resp = self.client.post(self.base_url, data=json.dumps(data[3]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(serial_number=data[3]["serial_number"]).count(), 2)
        self.assertEqual(Device.objects.filter(serial_number=data[3]["serial_number"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(serial_number=data[3]["serial_number"], status=Device.DECOM).count(), 1)
        resp = self.client.patch(
            f'{self.base_url}{resp.json()["id"]}/',
            data=json.dumps({"status": "dispose"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(
            f'{self.base_url}{resp.json()["id"]}/', data=json.dumps({"status": "prod"}), content_type="application/json"
        )
        self.assertEqual(resp.status_code, 400)

    def test_mgmt_ip_unique(self):
        data = self.test_data_set["mgmt_ip_unique"]
        resp = self.client.post(self.base_url, data=json.dumps(data[0]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[0]["mgmt_ip"]).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[0]["mgmt_ip"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[0]["mgmt_ip"], status=Device.DECOM).count(), 0)
        resp = self.client.post(self.base_url, data=json.dumps(data[1]), content_type="application/json")
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[1]["mgmt_ip"]).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[1]["mgmt_ip"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[1]["mgmt_ip"], status=Device.DECOM).count(), 0)
        resp = self.client.post(self.base_url, data=json.dumps(data[2]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(mgmt_ip=None).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=None, status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=None, status=Device.DECOM).count(), 0)
        resp = self.client.post(self.base_url, data=json.dumps(data[3]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(mgmt_ip=None).count(), 2)
        self.assertEqual(Device.objects.filter(mgmt_ip=None, status=Device.PROD).count(), 2)
        self.assertEqual(Device.objects.filter(mgmt_ip=None, status=Device.DECOM).count(), 0)
        resp = self.client.post(self.base_url, data=json.dumps(data[4]), content_type="application/json")
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[4]["mgmt_ip"]).count(), 2)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[4]["mgmt_ip"], status=Device.PROD).count(), 1)
        self.assertEqual(Device.objects.filter(mgmt_ip=data[4]["mgmt_ip"], status=Device.DECOM).count(), 1)
        resp = self.client.patch(
            f'{self.base_url}{resp.json()["id"]}/',
            data=json.dumps({"status": "dispose"}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)
        resp = self.client.patch(
            f'{self.base_url}{resp.json()["id"]}/', data=json.dumps({"status": "prod"}), content_type="application/json"
        )
        self.assertEqual(resp.status_code, 400)

    def test_update_device_status(self):
        data = self.test_data_set["update_device_status"]
        device0 = Device.objects.create(**data[0])
        device1 = Device.objects.create(**data[1])

        body = {"status": Device.MAINTAIN, "cr_number": "xxx", "cr_end_datetime": "2020-05-17T07:00:00.000+00:00"}
        with freeze_time(timezone.make_aware(datetime.datetime(2020, 5, 10))):
            resp = self.client.patch(
                f"{self.base_url}{device0.id}/", data=json.dumps(body), content_type="application/json"
            )
        self.assertEqual(resp.status_code, 200)
        device0.refresh_from_db()
        self.assertEqual(device0.status, Device.MAINTAIN)

        resp = self.client.patch(
            f"{self.base_url}{device1.id}/",
            data=json.dumps({"dev_class": Device.Aruba_LWAP}),
            content_type="application/json",
        )
        self.assertEqual(resp.status_code, 200)

        resp = self.client.patch(
            f"{self.base_url}{device1.id}/", data=json.dumps(body), content_type="application/json"
        )
        self.assertEqual(resp.status_code, 400)
        device1.refresh_from_db()
        self.assertEqual(device1.status, Device.DECOM)

        body = {"status": Device.DECOM}
        resp = self.client.patch(
            f"{self.base_url}{device0.id}/", data=json.dumps(body), content_type="application/json"
        )
        self.assertEqual(resp.status_code, 200)
        device0.refresh_from_db()
        self.assertEqual(device0.status, Device.DECOM)

        body = {"status": Device.DISPOSE}
        resp = self.client.patch(
            f"{self.base_url}{device0.id}/", data=json.dumps(body), content_type="application/json"
        )
        self.assertEqual(resp.status_code, 200)
        device0.refresh_from_db()
        self.assertEqual(device0.status, Device.DISPOSE)


class DeviceReportViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/report/device/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_DeviceViewSet.json")).read())
        tag_obj = DeviceTag.objects.create(**cls.test_data_set["preparation"]["tag"])
        for d in cls.test_data_set["preparation"]["location"].values():
            Location.objects.create(**d)
        Model.objects.create(**cls.test_data_set["preparation"]["model"])
        for d in cls.test_data_set["preparation"]["device"].values():
            Device.objects.create(**d).tags.add(tag_obj)

    def test_general(self):
        data_set = self.test_data_set["general_report"]
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], len(data_set))
        result = body["results"][0]
        expect_data = None
        for d in data_set:
            if d["id"] == result["id"]:
                expect_data = d
                break
        for k, v in expect_data.items():
            self.assertEqual(v, result[k], msg=k)

    def test_filter(self):
        filter_test_helper(self, self.test_data_set["filter"])

    def test_sorter(self):
        fields = [
            "id",
            "created_at",
            "last_updated",
            "location",
            "dev_class",
            "name",
            "snmp_version",
            "mgmt_ip",
            "status",
            "cr_number",
            "description",
            "serial_number",
            "vendor",
            "firmware_version",
            "mgmt_mac",
            "licenses",
            "cr_start_datetime",
            "cr_end_datetime",
            "location__network_code",
            "location__region",
            "device_model__pid",
        ]
        sorter_test_helper(self, fields)

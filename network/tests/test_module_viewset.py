import json
import os

from django.test import TestCase
from drf_extension.tool import filter_test_helper, sorter_test_helper

import lighthouse.const
from network.models import Device, Model, Module


class ModuleViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/module/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_ModuleViewSet.json")).read())
        Model.objects.create(**cls.test_data_set["preparation"]["device_model"])
        Device.objects.create(**cls.test_data_set["preparation"]["devices"][0])
        Device.objects.create(**cls.test_data_set["preparation"]["devices"][1])
        Model.objects.create(**cls.test_data_set["preparation"]["module_model"])
        modules = cls.test_data_set["preparation"]["module"]
        cls.module_0 = Module.objects.create(**modules[0])
        cls.module_1 = Module.objects.create(**modules[1])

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
            "device",
            "model",
            "name",
            "serial_number",
            "status",
            "is_missing",
            "replacement",
            "device__name",
            "model__pid",
            "model__eol",
            "model__eos",
            "model__eovs",
            "model__eosw",
        ]
        sorter_test_helper(self, fields)

    def test_delete(self):
        self.client.delete(path=f"{self.base_url}{self.module_0.id}/")
        is_module0_exist = Module.objects.filter(id=self.module_0.id).exists()
        self.assertEqual(False, is_module0_exist)
        is_module1_exist = Module.objects.filter(id=self.module_1.id).exists()
        self.assertEqual(True, is_module1_exist)

    def test_create(self):
        module = {"device": 1, "model": 1, "name": "xxx", "status": "prod", "serial_number": "sxxxxx"}
        resp = self.client.post(path=self.base_url, data=module)
        print(resp.json())
        self.assertEqual(201, resp.status_code)
        module_obj = Module.objects.filter(name=module["name"]).first()
        self.assertEqual(module["device"], module_obj.device_id)
        self.assertEqual(module["model"], module_obj.model_id)
        self.assertEqual(module["status"], module_obj.status)
        self.assertEqual(module["serial_number"], module_obj.serial_number)
        self.assertEqual(False, module_obj.is_missing)
        self.assertEqual("", module_obj.replacement)

    def test_patch(self):
        module_1 = {"serial_number": "sxxxxx"}
        resp = self.client.patch(
            path=f"{self.base_url}{self.module_0.id}/", data=module_1, content_type="application/json"
        )
        print(resp.json())
        self.assertEqual(200, resp.status_code)
        module_obj = Module.objects.filter(id=self.module_0.id).first()
        self.assertEqual(self.module_0.device_id, module_obj.device_id)
        self.assertEqual(self.module_0.model_id, module_obj.model_id)
        self.assertEqual(self.module_0.status, module_obj.status)
        self.assertEqual(module_1["serial_number"], module_obj.serial_number)
        self.assertEqual(self.module_0.is_missing, module_obj.is_missing)
        self.assertEqual(self.module_0.replacement, module_obj.replacement)

        module_2 = {"device": 2}
        resp = self.client.patch(
            path=f"{self.base_url}{self.module_0.id}/", data=module_2, content_type="application/json"
        )
        print(resp.json())
        self.assertEqual(200, resp.status_code)
        module_obj = Module.objects.filter(id=self.module_0.id).first()
        self.assertEqual(module_2["device"], module_obj.device_id)
        self.assertEqual(self.module_0.model_id, module_obj.model_id)
        self.assertEqual(self.module_0.status, module_obj.status)
        self.assertEqual(module_1["serial_number"], module_obj.serial_number)
        self.assertEqual(self.module_0.is_missing, module_obj.is_missing)
        self.assertEqual(self.module_0.replacement, module_obj.replacement)


class ModuleReportViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/report/module/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_ModuleViewSet.json")).read())
        Model.objects.create(**cls.test_data_set["preparation"]["module_model"])
        Model.objects.create(**cls.test_data_set["preparation"]["device_model"])
        Device.objects.create(**cls.test_data_set["preparation"]["devices"][0])
        for d in cls.test_data_set["preparation"]["module"]:
            Module.objects.create(**d)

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
            "device",
            "model",
            "name",
            "serial_number",
            "status",
            "is_missing",
            "replacement",
            "device__name",
            "model__pid",
            "model__eol",
            "model__eos",
            "model__eovs",
            "model__eosw",
        ]
        sorter_test_helper(self, fields)

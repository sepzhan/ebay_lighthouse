import json
import os

from django.test import TestCase
from drf_extension.tool import filter_test_helper, sorter_test_helper

import lighthouse.const
from network.models import Device, Model


class ModelViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/model/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_ModelViewSet.json")).read())
        Model.objects.create(**cls.test_data_set["preparation"]["model"])
        for d in cls.test_data_set["preparation"]["device"].values():
            Device.objects.create(**d)

    def test_general(self):
        data_set = self.test_data_set["general"]
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        print(json.dumps(body))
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
        fields = ["id", "created_at", "last_updated", "pid", "eol", "eos", "eovs", "eosw"]
        sorter_test_helper(self, fields)

    def test_get_id_pid_mapping(self):
        response = self.client.get(f"{self.base_url}id_pid_mapping/")
        mapping = response.data
        self.assertEqual(1, len(response.data))
        self.assertEqual({1}, set([item["id"] for item in mapping]))
        self.assertEqual({"2"}, set([item["pid"] for item in mapping]))

    def test_destory(self):
        response = self.client.delete(f"{self.base_url}1/")
        self.assertEqual(400, response.status_code)
        self.assertEqual("unable_to_delete", response.data["error"])
        self.assertEqual(
            [
                "Particulars:(\"Cannot delete some instances of model 'Model' "
                "because they are referenced through a protected foreign key: 'Device.device_model'\", "
                "<QuerySet [<Device: Device object (1)>]>)"
            ],
            response.data["detail"]["message"],
        )


class ModuleReportViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/report/model/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_ModelViewSet.json")).read())
        Model.objects.create(**cls.test_data_set["preparation"]["model"])

    def test_general(self):
        data_set = self.test_data_set["general_report"]
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        print(json.dumps(body))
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
        fields = ["id", "created_at", "last_updated", "pid", "eol", "eos", "eovs", "eosw"]
        sorter_test_helper(self, fields)

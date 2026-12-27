import json
import os

from django.test import TestCase
from drf_extension.tool import filter_test_helper, sorter_test_helper

import lighthouse.const
from network.models import Location, LocationTag


class LocationViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/location/"
        base_dir = os.path.dirname(__file__)
        with open(os.path.join(base_dir, "data_LocationViewSet.json"), "r") as f:
            cls.test_data_set: dict = json.load(f)
        for da in cls.test_data_set["preparation"]["tag"].values():
            LocationTag.objects.create(**da)
        d1 = cls.test_data_set["preparation"]["location"]["aac1"]
        l1 = Location.objects.create(**d1)
        l1.tags.add(1, 2)
        d2 = cls.test_data_set["preparation"]["location"]["xxx"]
        Location.objects.create(**d2)

    def test_general(self):
        data_set = self.test_data_set["general"]
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], len(data_set))
        result = body["results"][0]
        expect_data = None
        for da in data_set:
            if da["id"] == result["id"]:
                expect_data = da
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
            "region",
            "city",
            "network_code",
            "wpr_code",
            "site_location_code",
            "dc_env",
            "address",
            "work_hours",
            "contact_name",
            "contact_email",
            "contact_group",
            "longitude",
            "latitude",
            "annotation",
        ]
        sorter_test_helper(self, fields)


class LocationReportViewSetTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/report/location/"
        base_dir = os.path.dirname(__file__)
        with open(os.path.join(base_dir, "data_LocationViewSet.json"), "r") as f:
            cls.test_data_set: dict = json.load(f)
        for da in cls.test_data_set["preparation"]["tag"].values():
            LocationTag.objects.create(**da)
        d1 = cls.test_data_set["preparation"]["location"]["aac1"]
        l1 = Location.objects.create(**d1)
        l1.tags.add(1, 2)
        d2 = cls.test_data_set["preparation"]["location"]["xxx"]
        Location.objects.create(**d2)

    def test_general(self):
        data_set = self.test_data_set["general_report"]
        response = self.client.get(self.base_url)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], len(data_set))
        result = body["results"][0]
        expect_data = None
        for da in data_set:
            if da["id"] == result["id"]:
                expect_data = da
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
            "region",
            "city",
            "network_code",
            "wpr_code",
            "site_location_code",
            "dc_env",
            "address",
            "work_hours",
            "contact_name",
            "contact_email",
            "contact_group",
            "longitude",
            "latitude",
            "annotation",
        ]
        sorter_test_helper(self, fields)

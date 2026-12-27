import json
import os
from unittest.mock import patch

from django.core.paginator import Paginator
from django.test import TestCase
from drf_extension.tool import filter_test_helper, sorter_test_helper

import lighthouse.const
from net_tools.models import ClearPassGroupNameToOwner, EndpointOwner


class ClearPassGroupTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # create clearpass group
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/net_tools/clear_pass_owner/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_EndpointSearch.json")).read())
        clear_pass_group = cls.test_data_set["clear_pass_group"]
        for i in clear_pass_group:
            ClearPassGroupNameToOwner.objects.create(**i)

    def test_filter(self):
        filter_test_helper(self, self.test_data_set["filter2"])

    def test_sorter(self):
        fields = [
            "id",
            "group_name",
            "app_support_owner",
            "app_sys",
            "support_DL",
        ]
        sorter_test_helper(self, fields)

    def test_create_clearpass_group(self):
        new_obj = {
            "group_name": "group_name_new",
            "app_support_owner": "owner_new",
            "app_sys": "sys_new",
            "support_DL": "supportDL_new@ebay.com",
        }
        resp = self.client.post(self.base_url, json.dumps(new_obj), content_type="application/json")
        self.assertEqual(201, resp.status_code)

    def test_update_clearpass_group(self):
        data = self.test_data_set["clear_pass_group"]
        cpg0 = ClearPassGroupNameToOwner.objects.create(**data[0])
        new_obj = {
            "group_name": "group_name000",
            "app_support_owner": "owner000",
            "app_sys": "sys000",
            "support_DL": "supportDL000@ebay.com",
        }
        resp = self.client.patch(f"{self.base_url}{cpg0.id}/", json.dumps(new_obj), content_type="application/json")
        self.assertEqual(200, resp.status_code)

    def test_list_clearpass_group(self):
        resp = self.client.get(self.base_url, content_type="application/json")
        self.assertEqual(200, resp.status_code)
        self.assertEqual(3, json.loads(resp.content.decode())["count"])

    def test_delete_clearpass_group(self):
        data = self.test_data_set["clear_pass_group"]
        cpg0 = ClearPassGroupNameToOwner.objects.create(**data[0])
        resp = self.client.delete(f"{self.base_url}{cpg0.id}/", content_type="application/json")
        self.assertEqual(204, resp.status_code)
        obj_list = ClearPassGroupNameToOwner.objects.all()
        self.assertEqual(3, len(obj_list))


class EndpointSearchTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # create endpoint
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/net_tools/endpoint_owner/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_EndpointSearch.json")).read())
        endpoint_owner = cls.test_data_set["endpoint_owner"]
        for i in endpoint_owner:
            EndpointOwner.objects.create(**i)

    def test_filter(self):
        filter_test_helper(self, self.test_data_set["filter1"])

    def test_sorter(self):
        fields = [
            "id",
            "device_name",
            "is_expired",
            "last_sync_time",
            "endpoint_mac",
            "endpoint_ip",
            "endpoint_name",
            "endpoint_owner",
            "endpoint_type",
            "platform",
        ]
        self._sorter_test_helper(fields)

    def _sorter_test_helper(self: TestCase, fields):
        for field_name in fields:
            msg = f"field_name: {field_name}"
            with patch(
                "rest_framework.pagination.PageNumberPagination.django_paginator_class", wraps=Paginator
            ) as mock:
                query = {"ordering": field_name, "device_name": "device_name0"}
                resp = self.client.get(self.base_url, query)  # type: ignore
                self.assertEqual(200, resp.status_code, msg=msg)
                queryset = mock.call_args.args[0]
                self.assertEqual(1, len(queryset.query.order_by), msg=field_name)
                self.assertEqual(field_name, queryset.query.order_by[0])

import datetime
import json
import os

from django.conf import settings
from django.test import TestCase
from django.utils import timezone
from drf_extension.tool import filter_test_helper, sorter_test_helper
from freezegun import freeze_time

import lighthouse.const
from net_tools.models import EndPointInfo, InterfaceBase


class SearchTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        # create interface
        cls.base_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/net_tools/interface/"
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(open(os.path.join(base_dir, "data_InterfaceQuery.json")).read())
        interfaces = cls.test_data_set["preparation"]
        for i in interfaces:
            InterfaceBase.objects.create(**i)

    def test_filter(self):
        filter_test_helper(self, self.test_data_set["filter"])

    def test_sorter(self):
        fields = [
            "id",
            "device_name",
            "name",
            "description",
            "ad_status",
            "op_status",
            "layer",
            "mac_addr",
            "is_expired",
            "update_flag",
            "last_updated",
            "location",
            "module",
            "type",
            "l2_type",
            "speed",
            "duplex",
            "vlan_list",
            "is_maintain",
            "cr_number",
            "cr_end_datetime",
        ]
        sorter_test_helper(self, fields)

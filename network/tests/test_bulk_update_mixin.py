import datetime
import json
import os

from django.test import TestCase

import lighthouse
from network.models import Device, Location, Model


class TestBulkUpdateMixin(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.baseurl = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device/bulk_update/"
        base_dir = os.path.dirname(__file__)
        data = json.loads(open(os.path.join(base_dir, "data_BulkUpdateMixin.json")).read())

        locations = data["locations"]
        Location.objects.create(**locations[0])
        Model.objects.create(id=1, pid="1", type="device")
        devices = data["devices"]
        for device in devices:
            cls.device0 = Device.objects.create(**device)

    def test_request_bulk_update(self):
        after_two_days = (datetime.datetime.now() + datetime.timedelta(days=2)).strftime("%Y-%m-%dT%H:%M:%SZ")
        resp = self.client.patch(
            self.baseurl,
            data=json.dumps(
                [
                    {"id": 1, "status": Device.MAINTAIN, "cr_end_datetime": after_two_days, "cr_number": "xxx"},
                    {"id": 2, "status": Device.MAINTAIN, "cr_end_datetime": after_two_days, "cr_number": "xxx"},
                    {"id": 3, "status": Device.MAINTAIN, "cr_end_datetime": after_two_days, "cr_number": "xxx"},
                ]
            ),
            content_type="application/json",
        )
        self.assertEqual(204, resp.status_code)
        devices = Device.objects.all()
        self.assertEqual(Device.MAINTAIN, devices.filter(id=1).first().status)

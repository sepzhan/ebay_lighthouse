import datetime
import json

from django.test import TestCase
from django.utils import timezone

from alert.models import MaintenanceNotice


class MaintenanceNoticeTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        mnobjs = cls.mnobjs = [
            {
                "id": 1,
                "created_at": timezone.make_aware(datetime.datetime(2024, 8, 6, 10)),
                "display_start": timezone.make_aware(datetime.datetime(2024, 8, 7, 9)),
                "display_end": timezone.make_aware(datetime.datetime(2024, 8, 7, 12)),
                "notice_summary": "Some functions are under maintenance from 08/07/2024 9:00 AM to 12:00 AM PDT",
                "notice_detail": ["Alert Self-healing", "Quick Allow List", "Port Provisioning", "LB Cert Renewal"],
            },
            {
                "id": 2,
                "created_at": timezone.make_aware(datetime.datetime(2024, 8, 8, 10)),
                "display_start": timezone.make_aware(datetime.datetime(2024, 8, 9, 16)),
                "display_end": timezone.make_aware(datetime.datetime(2024, 8, 9, 18)),
                "notice_summary": "Some functions are under maintenance from 08/09/2024 16:00 PM to 18:00 PM PDT",
                "notice_detail": ["Quick Allow List", "Port Provisioning"],
            },
        ]
        cls.mnobj0 = MaintenanceNotice.objects.create(**mnobjs[0])
        cls.mnobj1 = MaintenanceNotice.objects.create(**mnobjs[1])
        cls.base_url_list_and_create = "/lighthouse/api/v1/alert/maintenance_notice/"
        cls.base_url_update = "/lighthouse/api/v1/alert/maintenance_notice/%s/" % (cls.mnobj0.id)

    def test_get_maintenance_notice_record(self):
        truth = [
            {
                "display_start": "2024-08-07T09:00:00Z",
                "display_end": "2024-08-07T12:00:00Z",
                "notice_summary": "Some functions are under maintenance from 08/07/2024 9:00 AM to 12:00 AM PDT",
                "notice_detail": ["Alert Self-healing", "Quick Allow List", "Port Provisioning", "LB Cert Renewal"],
            },
            {
                "display_start": "2024-08-09T16:00:00Z",
                "display_end": "2024-08-09T18:00:00Z",
                "notice_summary": "Some functions are under maintenance from 08/09/2024 16:00 PM to 18:00 PM PDT",
                "notice_detail": ["Quick Allow List", "Port Provisioning"],
            },
        ]
        response = self.client.get(self.base_url_list_and_create)
        self.assertEqual(response.status_code, 200)
        body = response.data
        self.assertEqual(body["count"], 2)
        result = [r for r in body["results"]]
        print(json.dumps(result))
        for k, v in truth[0].items():
            self.assertEqual(v, result[0][k], msg=k)
        for k, v in truth[1].items():
            self.assertEqual(v, result[1][k], msg=k)

    def test_create_maintenance_notice_record(self):
        truth = {
            "display_start": "2024-08-11T11:00:00Z",
            "display_end": "2024-08-11T14:00:00Z",
            "notice_summary": "Some functions are under maintenance from 08/11/2024 11:00 AM to 14:00 PM PDT",
            "notice_detail": ["Quick Allow List", "Port Provisioning", "LB Cert Renewal"],
        }
        data = {
            "display_start": "2024-08-11T11:00:00Z",
            "display_end": "2024-08-11T14:00:00Z",
            "notice_summary": "Some functions are under maintenance from 08/11/2024 11:00 AM to 14:00 PM PDT",
            "notice_detail": ["Quick Allow List", "Port Provisioning", "LB Cert Renewal"],
        }
        response = self.client.post(
            path=self.base_url_list_and_create,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xizhan1"},
        )
        self.assertEqual(response.status_code, 201)
        body = response.data
        for k, v in truth.items():
            self.assertEqual(v, body[k], msg=k)

    def test_update_maintenance_notice_record(self):
        truth = {
            "notice_summary": "Some functions are under maintenance from 08/07/2024 10:00 AM to 12:00 AM PDT",
            "notice_detail": ["Alert Self-healing", "LB Cert Renewal"],
        }
        data = {
            "notice_summary": "Some functions are under maintenance from 08/07/2024 10:00 AM to 12:00 AM PDT",
            "notice_detail": ["Alert Self-healing", "LB Cert Renewal"],
        }
        response1 = self.client.patch(
            path=self.base_url_update,
            data=json.dumps(data),
            content_type="application/json",
            **{"HTTP_USER": "xizhan1"},
        )
        body1 = response1.data
        print(body1)
        self.assertEqual(response1.status_code, 200)
        for k, v in truth.items():
            self.assertEqual(v, body1[k], msg=k)

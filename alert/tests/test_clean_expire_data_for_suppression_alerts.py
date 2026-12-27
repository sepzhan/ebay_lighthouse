# coding:utf-8
__author__ = 'xizhan'

import datetime

from django.test import TestCase
from django.utils import timezone

from ..models import AlertMuteRule
from ..tasks import clean_expire_data_for_suppression_alerts


class CleanArchivedEventTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        suppression_alerts = [
            {
                "id": 1,
                "host_name": "host1",
                "brief": "brief1",
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "expire_datetime": '2019-1-13T14:41:58.713424Z',
                "is_active": True,
                "creator": 'xizhan'
            },
            {
                "id": 2,
                "host_name": "host1",
                "brief": "brief1",
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "expire_datetime": timezone.now() - datetime.timedelta(days=13),
                "is_active": True,
                "creator": 'xizhan'
            },
            {
                "id": 3,
                "host_name": "host1",
                "brief": "brief1",
                "message": 'AFEB Exhaust B temperature sensor Temperature 58 C',
                "expire_datetime": timezone.now(),
                "is_active": True,
                "creator": 'xizhan'
            },
        ]
        for a in suppression_alerts:
            AlertMuteRule.objects.create(**a)

    def test_clean_14d_data(self):
        self.assertEqual(3, AlertMuteRule.objects.count())
        clean_expire_data_for_suppression_alerts()  # after clean data
        self.assertEqual(2, AlertMuteRule.objects.count())

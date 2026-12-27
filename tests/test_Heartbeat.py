import datetime

from django.test import TestCase
from freezegun import freeze_time

from utils.heart_beat import Heartbeat


class HeartbeatTestCase(TestCase):

    def test_heartbeat(self):
        # write last_beat while init
        fake_now = '2020-01-01T00:00:10+00:00'
        fake_now_time = datetime.datetime.fromisoformat(fake_now).timestamp()
        with freeze_time(fake_now):
            heartbeat = Heartbeat()
        with open('./last_beat') as f:
            self.assertEqual(int(float(f.read())), int(fake_now_time))
        # not write last_beat if interval less than 60s
        fake_now = '2020-01-01T00:00:20+00:00'
        with freeze_time(fake_now):
            heartbeat.pulsate()
        with open('./last_beat') as f:
            self.assertEqual(int(float(f.read())), int(fake_now_time))
        # write new last_beat if interval more than 60s
        fake_now = '2020-01-01T00:01:11+00:00'
        fake_now_time = datetime.datetime.fromisoformat(fake_now).timestamp()
        with freeze_time(fake_now):
            heartbeat.pulsate()
        with open('./last_beat') as f:
            self.assertEqual(int(float(f.read())), int(fake_now_time))

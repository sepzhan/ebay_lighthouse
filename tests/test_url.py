from django.test import TestCase, Client


class LivenessProbeTestCase(TestCase):
    def test_liveness_probe(self):
        c = Client()
        resp = c.get('/lighthouse/api/v1/livenessprobe')
        self.assertEqual(resp.status_code, 200)

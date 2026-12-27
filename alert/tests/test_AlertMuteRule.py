# coding:utf-8
__author__ = 'cwang14'

import json
import os
import datetime

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from alert.models import AlertMuteRule
from alert.serializers import AlertMuteRuleSerializer


class AlertMuteRuleTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        base_dir = os.path.dirname(__file__)
        cls.test_data_set = json.loads(
            open(os.path.join(
                base_dir, 'data_AlertMuteRule.json')).read())
        cls.url = '/lighthouse/api/v1/alert/mute_rule/'

    def test_create_rule(self):
        create_alter_mute_rule = self.test_data_set['create_alter_mute_rule']
        freeze_datetime = timezone.now()
        with freeze_time(freeze_datetime):
            response = self.client.post(self.url, json.dumps(create_alter_mute_rule),
                                        content_type='application/json',
                                        **{'HTTP_USER': 'jim'})
        self.assertEqual(201, response.status_code)
        rules = AlertMuteRule.objects.all()
        self.assertEqual('host1', rules[0].host_name)
        self.assertEqual('**:**', rules[0].brief)
        self.assertEqual('***', rules[0].message)
        self.assertEqual(freeze_datetime + datetime.timedelta(hours=24),
                         rules[0].expire_datetime)
        self.assertEqual(True, rules[0].is_active)
        self.assertEqual('jim', rules[0].creator)

    def test_create_rules(self):
        create_alter_mute_rules = self.test_data_set['create_alter_mute_rules']
        freeze_datetime = timezone.now()
        with freeze_time(freeze_datetime):
            response = self.client.post(self.url, json.dumps(create_alter_mute_rules),
                                        content_type='application/json',
                                        **{'HTTP_USER': 'jim'})
        self.assertEqual(201, response.status_code)
        rules = AlertMuteRule.objects.all()
        self.assertEqual('host2', rules[0].host_name)
        self.assertEqual('**:**', rules[0].brief)
        self.assertEqual('***', rules[0].message)
        self.assertEqual(freeze_datetime + datetime.timedelta(hours=24),
                         rules[0].expire_datetime)
        self.assertEqual(True, rules[0].is_active)
        self.assertEqual('jim', rules[0].creator)
        self.assertEqual('host3', rules[1].host_name)
        self.assertEqual('##:##', rules[1].brief)
        self.assertEqual('###', rules[1].message)
        self.assertEqual(freeze_datetime + datetime.timedelta(hours=24),
                         rules[1].expire_datetime)
        self.assertEqual(True, rules[1].is_active)
        self.assertEqual('jim', rules[1].creator)

    def test_delete_rule(self):
        remove_alert_mute_rule = self.test_data_set['remove_alert_mute_rule']
        AlertMuteRule.objects.create(**remove_alert_mute_rule)
        self.assertEqual(True, AlertMuteRule.objects.filter(id=1).exists())
        response = self.client.delete(f'{self.url}1/', content_type='application/json')
        self.assertEqual(204, response.status_code)
        self.assertEqual(False, AlertMuteRule.objects.filter(id=1).exists())

    def test_list_rules(self):
        list_alert_mute_rules = self.test_data_set['list_alert_mute_rules']
        AlertMuteRule.objects.create(**list_alert_mute_rules[0])
        AlertMuteRule.objects.create(**list_alert_mute_rules[1])
        response = self.client.get(f'{self.url}', content_type='application/json')
        self.assertEqual(200, response.status_code)
        self.assertEqual(2, len(response.data['results']))
        self.assertEqual(2, response.data['results'][0]['id'])
        self.assertEqual('host5', response.data['results'][0]['host_name'])
        self.assertEqual('**:**', response.data['results'][0]['brief'])
        self.assertEqual('***', response.data['results'][0]['message'])
        self.assertEqual('2020-07-18T07:00:00Z',
                         response.data['results'][0]['expire_datetime'])
        self.assertEqual('jim', response.data['results'][0]['creator'])
        self.assertEqual(3, response.data['results'][1]['id'])
        self.assertEqual('host6', response.data['results'][1]['host_name'])
        self.assertEqual('##:##', response.data['results'][1]['brief'])
        self.assertEqual('###', response.data['results'][1]['message'])
        self.assertEqual('2020-07-19T07:00:00Z',
                         response.data['results'][1]['expire_datetime'])
        self.assertEqual('sam', response.data['results'][1]['creator'])

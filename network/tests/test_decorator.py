# coding:utf-8
__author__ = 'cwang14'

import json
from unittest import mock
from unittest.mock import patch

from django.test import TestCase

from utils.decorator import single_task

import os


@single_task(timeout=10)
def tool_func():
    ...


@mock.patch.dict(os.environ, {"node_name": "node_name", "pod_name": "pod_name"},
                 clear=True)
class TestDecorator(TestCase):
    @patch('utils.decorator.RedisHandler.get_or_set_single_lock_with_timeout',
           return_value=None)
    @patch('utils.decorator.RedisHandler.release_lock')
    def test_single_task0(self, mock_del, mock_get):
        tool_func()
        data = json.dumps({'cur_node': "node_name",
                           'cur_pod': "pod_name"})
        mock_get.assert_called_once_with(f'tool_func.lock', data,
                                         lock_timeout=10)
        mock_del.assert_called_once_with(f'tool_func.lock', data)

    @patch('utils.decorator.RedisHandler.get_or_set_single_lock_with_timeout',
           return_value=json.dumps({'cur_node': "node_name",
                                    'cur_pod': "pod_name"}))
    @patch('utils.decorator.RedisHandler.release_lock')
    def test_single_task1(self, mock_del, mock_get):
        tool_func()
        data = json.dumps({'cur_node': "node_name",
                           'cur_pod': "pod_name"})
        self.assertEqual(0, mock_del.call_count)
        mock_get.assert_called_once_with(f'tool_func.lock', data,
                                         lock_timeout=10)

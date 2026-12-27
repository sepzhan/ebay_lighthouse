import json
import os
from unittest.mock import patch

from django.test import TestCase

import lighthouse.const


class TraceLogTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.device_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/device/"
        cls.location_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/location/"
        cls.rack_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/rack/"
        cls.location_tag_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/location-tag/"
        cls.module_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/module/"
        cls.module_model_url = f"/{lighthouse.const.PROJECT_NAME}/api/v1/network/model/"
        base_dir = os.path.dirname(__file__)
        cls.location_obj = json.loads(open(os.path.join(base_dir, "data_TraceLog.json")).read())["location"]

    @patch("common.middleware.logger")
    def test_access_log(self, mock_logger):
        # post log test
        resp = self.client.post(
            self.location_url,
            json.dumps(self.location_obj["aac1"]),
            content_type="application/json",
            **{"HTTP_USER": "jim"},
        )
        id = resp.json()["id"]
        log_msg = f'Request: \n[User]: jim \n[Method]: POST \n[Path]: /lighthouse/api/v1/network/location/ \n[Auth]: None \n[Body]: {{"id": {self.location_obj["aac1"]["id"]}, "network_code": "aac1", "region": "emea", "city": "Aachen", "wpr_code": "aah02", "site_location_code": "", "dc_env": "", "address": "Karmeliterstrasse 10", "work_hours": "", "contact_name": "", "contact_email": "", "contact_group": "", "longitude": "6.0819", "latitude": "50.7691", "annotation": ""}} \nResponse: <Response status_code=201, "application/json">'
        mock_logger.info.assert_called_once_with(log_msg)
        # update log test
        self.client.patch(
            f"{self.location_url}{id}/",
            json.dumps({"city": "dalian"}),
            content_type="application/json",
            **{"HTTP_USER": "jim"},
        )
        log_msg = f'Request: \n[User]: jim \n[Method]: PATCH \n[Path]: /lighthouse/api/v1/network/location/{id}/ \n[Auth]: None \n[Body]: {{"city": "dalian"}} \nResponse: <Response status_code=200, "application/json">'
        mock_logger.info.assert_called_with(log_msg)
        self.assertEqual(2, mock_logger.info.call_count)
        # get log test
        self.client.get(path=f"{self.location_url}{id}/")
        self.assertEqual(2, mock_logger.info.call_count)
        # delete log test
        self.client.delete(path=f"{self.location_url}{id}/")
        log_msg = f"Request: \n[User]: unknow \n[Method]: DELETE \n[Path]: /lighthouse/api/v1/network/location/{id}/ \n[Auth]: None \nResponse: <Response status_code=204>"
        mock_logger.info.assert_called_with(log_msg)
        self.assertEqual(3, mock_logger.info.call_count)

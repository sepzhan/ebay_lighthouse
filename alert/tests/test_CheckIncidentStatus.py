# coding:utf-8
__author__ = "cwang14"

from unittest.mock import patch

from django.test import TestCase


class IncidentTicketStatusTestCase(TestCase):
    @patch("utils.snow.SNowHandler.is_incident_ticket_num_validate", return_value=True)
    def test_check_incident_ticket_status(self, mock_is_incident_ticket_num_validate):
        incident_ticket_num = "XXX111"
        response = self.client.get(f"/lighthouse/api/v1/check_incident_validation/{incident_ticket_num}/")
        self.assertEqual(200, response.status_code)
        self.assertEqual({"is_validate": True}, response.data)
        mock_is_incident_ticket_num_validate.assert_called_once_with(incident_ticket_num=incident_ticket_num)

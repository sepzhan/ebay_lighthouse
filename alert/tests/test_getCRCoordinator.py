from unittest.mock import patch

from django.test import TestCase


class CRCoordinatorTestCase(TestCase):
    @patch("utils.snow.SNowHandler.get_cr_coordinator", return_value="xizhan")
    def test_check_cr_coordinator(self, mock_get_cr_coordinator):
        cr_number = "cr111"
        response = self.client.get(f"/lighthouse/api/v1/get_cr_coordinator/{cr_number}/")
        self.assertEqual(200, response.status_code)
        self.assertEqual({"coordinator": "xizhan"}, response.data)
        mock_get_cr_coordinator.assert_called_once_with(cr_number=cr_number)

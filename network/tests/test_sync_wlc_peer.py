from unittest.mock import MagicMock, patch

from django.test import TestCase

from network.models import WlcPeer
from network.tasks.misc_tasks import sync_controller_peer_relation
from utils.aruba_api import fetch_wlc_peer_relation


class TestFetchWlcPeerRelation(TestCase):
    @patch("utils.aruba_api.get_device_info_from_airwave_server")
    @patch("utils.aruba_api.settings")
    @patch("utils.aruba_api.logger")
    def test_fetch_wlc_peer_relation(self, mock_logger, mock_settings, mock_get_device_info):
        mock_settings.WLC_PEER_SYNC_EMAIL_SEND_TAG = "test_tag"

        mock_response = MagicMock()
        mock_response.content = b"""
        <root>
            <ap>
                <device_category>controller</device_category>
                <folder>folder1</folder>
                <name>name1</name>
            </ap>
            <ap>
                <device_category>controller</device_category>
                <folder>folder1</folder>
                <name>name2</name>
            </ap>
            <ap>
                <device_category>controller</device_category>
                <folder>folder2</folder>
                <name>name3</name>
            </ap>
        </root>
        """
        mock_get_device_info.return_value = mock_response

        result = fetch_wlc_peer_relation("test_uri")

        self.assertEqual(result, {"name2": "name1", "name1": "name2"})

        mock_get_device_info.assert_called_once_with("test_uri")

        mock_logger.error.assert_called_with("test_tag can not find WLC peer for name3")

    @patch("network.tasks.misc_tasks.get_fetch_wlc_peer_relation")
    def test_sync_controller_peer_relation_update(self, mock_get_fetch_wlc_peer_relation):
        # Mock the response from get_fetch_wlc_peer_relation
        WlcPeer.objects.create(wlc_name="existing_wlc", peer_name="existing_peer_0")
        mock_get_fetch_wlc_peer_relation.return_value = (
            {"existing_wlc": "existing_peer_1", "not_existing_wlc": "not_existing_peer"},
            [],
        )

        # Call the function
        sync_controller_peer_relation()

        # Assert the mocks were called correctly
        mock_get_fetch_wlc_peer_relation.assert_called_once()
        updated_obj = WlcPeer.objects.filter(wlc_name="existing_wlc").first()
        self.assertEqual("existing_peer_1", updated_obj.peer_name)
        created_qs = WlcPeer.objects.filter(wlc_name="not_existing_wlc")
        self.assertEqual(True, created_qs.exists())
        self.assertEqual("not_existing_peer", created_qs.first().peer_name)

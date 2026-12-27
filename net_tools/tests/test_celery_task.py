import datetime
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone
from freezegun import freeze_time

from net_tools.models import EndpointOwner, InterfaceBase
from net_tools.tasks import (
    del_useless_interface_of_interfacebase_table,
    update_cr_info_of_interfacebase_table,
    update_endpoint_info_from_clearpass,
)
from net_tools.tests.data_CeleryTask import device, endpoint_owner_data, interfaces
from network.models import Device


class NettoolCeleryTask(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.interface_0 = InterfaceBase.objects.create(**interfaces[0])
        cls.interface_1 = InterfaceBase.objects.create(**interfaces[1])
        cls.device_0 = Device.objects.create(**device[0])
        cls.device_1 = Device.objects.create(**device[1])
        cls.device_2 = Device.objects.create(**device[2])
        cls.endpoint_0 = EndpointOwner.objects.create(**endpoint_owner_data[0])
        cls.endpoint_1 = EndpointOwner.objects.create(**endpoint_owner_data[1])
        cls.endpoint_2 = EndpointOwner.objects.create(**endpoint_owner_data[2])
        cls.endpoint_3 = EndpointOwner.objects.create(**endpoint_owner_data[3])

    @patch("net_tools.tasks.logger")
    def test_del_useless_interface_of_interfacebase_table(self, mock_logger):
        freeze_datetime = timezone.now() + datetime.timedelta(hours=6)
        with freeze_time(freeze_datetime):
            del_useless_interface_of_interfacebase_table()
        self.interface_0.refresh_from_db()
        self.interface_1.refresh_from_db()

        self.assertEqual("ams0-dc01", self.interface_0.device_name)
        self.assertEqual("interface0", self.interface_0.name)
        self.assertEqual("70:61:7B:3A:69:88", self.interface_0.mac_addr)

        self.assertEqual("ams0-dc02", self.interface_1.device_name)
        self.assertEqual("interface1", self.interface_1.name)
        self.assertEqual("70:61:7B:3A:69:89", self.interface_1.mac_addr)

        del_interfaces = [self.interface_0.name]
        freeze_datetime = timezone.now() + datetime.timedelta(days=1)
        with freeze_time(freeze_datetime):
            del_useless_interface_of_interfacebase_table()
        self.interface_1.refresh_from_db()
        self.assertEqual("ams0-dc02", self.interface_1.device_name)
        self.assertEqual("interface1", self.interface_1.name)
        self.assertEqual("70:61:7B:3A:69:89", self.interface_1.mac_addr)
        log_msg = f"interfaces {del_interfaces} was last updated a day ago,so delete these interfaces"
        self.assertEqual(log_msg, mock_logger.info.call_args_list[0].args[0])

    def test_update_cr_info_of_interfacebase_table(self):
        freeze_datetime = datetime.datetime(2021, 12, 14)
        with freeze_time(freeze_datetime):
            self.interface_2 = InterfaceBase.objects.create(**interfaces[2])
            self.interface_3 = InterfaceBase.objects.create(**interfaces[3])

        self.assertEqual("2021-12-14 00:00:00+00:00", str(self.interface_2.last_updated))
        self.assertEqual("2021-12-14 00:00:00+00:00", str(self.interface_3.last_updated))

        freeze_datetime = datetime.datetime(2021, 12, 15)
        with freeze_time(freeze_datetime):
            update_cr_info_of_interfacebase_table()

        self.interface_2.refresh_from_db()
        self.interface_3.refresh_from_db()

        self.assertEqual("", self.interface_2.cr_number)
        self.assertEqual(None, self.interface_2.cr_end_datetime)
        self.assertEqual(False, self.interface_2.is_maintain)
        self.assertEqual("2021-12-15 00:00:00+00:00", str(self.interface_2.last_updated))

        self.assertEqual("xxxxxx", self.interface_3.cr_number)
        self.assertEqual(timezone.make_aware(datetime.datetime(2021, 12, 16)), self.interface_3.cr_end_datetime)
        self.assertEqual(True, self.interface_3.is_maintain)
        self.assertEqual("2021-12-15 00:00:00+00:00", str(self.interface_2.last_updated))

    @patch(
        "utils.clearpass_api.ClearPassHandler._get_endpoint_list_from_clearpass",
        side_effect=[
            [],
            [
                {
                    "switch_port": "interface1",
                    "endpoint_type": "eBay_Poly_ZoomRoom_Panel",
                    "endpoint_owner": "MediaServicesInfra@ebay.com",
                    "port_description": "desc1",
                    "port_status": True,
                    "endpoint_name": "70617B3A6988",
                    "endpoint_mac": "70:61:7B:3A:69:89",
                    "endpoint_ip": "111.111.111.111",
                }
            ],
            [
                {
                    "switch_port": "interface0",
                    "endpoint_type": "eBay_Samsung_Display",
                    "endpoint_owner": "aaa@ebay.com",
                    "port_description": "desc0",
                    "port_status": True,
                    "endpoint_name": "04b9e393b45a",
                    "endpoint_mac": "70:61:7B:3A:69:88",
                    "endpoint_ip": "222.222.222.222",
                }
            ],
        ],
    )
    def test_update_endpoint_info_from_clearpass(self, mock_clearpass):
        update_endpoint_info_from_clearpass()
        new_endpoint_0 = EndpointOwner.objects.filter(device_name=self.endpoint_0.device_name).first()
        self.assertEqual("aaa@ebay.com", new_endpoint_0.endpoint_owner)
        self.assertEqual(EndpointOwner.CLEARPASS, new_endpoint_0.platform)
        new_endpoint_1 = EndpointOwner.objects.filter(device_name=self.endpoint_1.device_name).first()
        self.assertNotEqual(timezone.make_aware(datetime.datetime(2021, 11, 11)), new_endpoint_1.last_sync_time)
        self.assertEqual(EndpointOwner.CLEARPASS, new_endpoint_1.platform)
        new_endpoint_2 = EndpointOwner.objects.filter(device_name=self.endpoint_2.device_name).first()
        self.assertEqual(self.endpoint_2.id, new_endpoint_2.id)

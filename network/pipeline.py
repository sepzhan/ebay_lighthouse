import logging
from typing import Any

from network.models import Device
from network.utils.structures import ApControllerInfo, ApLivenessResult, ApSwitchInfo
from utils.alert import create_alert, send_alert

logger = logging.getLogger(__name__)


class BasePipeline:
    def do_parse(self, info: Any) -> Any:
        return info

    def do_filter(self, info: Any) -> Any:
        return info

    def do_handle(self, info: Any) -> None:
        raise NotImplementedError

    def run(self, message: Any) -> None:
        info = self.do_parse(message)
        if not (info := self.do_filter(info)):
            return
        self.do_handle(info)


class ApControllerRelationPipeline(BasePipeline):
    @staticmethod
    def do_handle(ap_controller_info: ApControllerInfo) -> None:
        ap_info = ap_controller_info["ap_info"]
        wlc_queryset = Device.objects.filter(dev_class=Device.Aruba_WLC).values_list("mgmt_ip", "name")
        wlc_dict = dict(wlc_queryset)
        map_info = []
        for i in ap_info:
            query_set = Device.objects.filter(name=i["ap_name"], dev_class=Device.Aruba_LWAP)
            if not query_set.exists():
                logger.error(f'AP: {i["ap_name"]} does not exist in the lighthouse!')
                continue
            ap = query_set.first()
            assert ap is not None
            ap.controller_ip, ap.controller_name = i["controller_ip"], wlc_dict[i["controller_ip"]]
            map_info.append((ap.controller_ip, ap.controller_name))
            ap.save(update_fields=["controller_ip", "controller_name"])
        query_set = Device.objects.filter(name=ap_controller_info["controller_name"], dev_class=Device.Aruba_WLC)
        if not query_set.exists():
            logger.error(f'Controller: {ap_controller_info["controller_name"]} ' f"does not exist in the lighthouse!")
            return
        controller = query_set.first()
        assert controller is not None
        controller.wlc_connected_ap_num = ap_controller_info["ap_count"]
        controller.save(update_fields=["wlc_connected_ap_num"])


class ApSwitchRelationPipeline(BasePipeline):
    @staticmethod
    def do_handle(ap_switch_info: ApSwitchInfo) -> None:
        ap_switch_list = ap_switch_info["ap_switch_list"]
        for i in ap_switch_list:
            if not Device.objects.filter(name=i["switch_name"], dev_class__in=[*Device.SWITCH]).exists():
                logger.error(f'Switch: {i["switch_name"]} does not exist in the lighthouse!')
                continue

            query_set = Device.objects.filter(name=i["ap_name"], dev_class=Device.Aruba_LWAP)
            if not query_set.exists():
                logger.error(f'AP: {i["ap_name"]} does not exist in the lighthouse!')
                continue
            ap = query_set.first()
            assert ap is not None
            ap.uplink_hostname = i["switch_name"]
            ap.uplink_interface = i["switch_port"]
            ap.save(update_fields=["uplink_hostname", "uplink_interface"])


class ApLivenessResultPipeline(BasePipeline):
    @staticmethod
    def do_handle(ap_liveness_result: ApLivenessResult) -> None:
        ap_status_list = ap_liveness_result["ap_status"]
        for i in ap_status_list:
            qs = Device.objects.filter(liveness=Device.CHECKING, dev_class=Device.Aruba_LWAP, name=i["name"])
            if not qs.exists():
                continue

            ap_obj = qs.first()
            assert ap_obj is not None
            if i["status"].lower() == "up":
                ap_obj.liveness = Device.ALIVE
            else:
                ap_obj.liveness = Device.LOST
                text = f"AP status is down after Cr windows, detail: ap: {ap_obj.name}, " f"CR: {ap_obj.cr_number}"
                tags = {"class": "HW Status", "detail": "AP Down", "device_name": ap_obj.name}
                alert = create_alert(hostname=ap_obj.name, tags=tags, text=text)
                send_alert(alert)
            ap_obj.cr_number, ap_obj.cr_type = "", Device.NO_CR
            ap_obj.cr_start_datetime, ap_obj.cr_end_datetime = None, None
            ap_obj.liveness_check_start_datetime = None
            ap_obj.save(
                update_fields=[
                    "liveness",
                    "cr_number",
                    "cr_type",
                    "cr_start_datetime",
                    "cr_end_datetime",
                    "liveness_check_start_datetime",
                ]
            )

import logging
import re

from celery import shared_task
from django.conf import settings

from network.models import Device, Location, Model
from network.utils.aruba import (
    add_ap_device_handler,
    category_dev,
    decomed_ap_device_handler,
    ignored_ap_device_handler,
    miss_ap_device_handler,
    update_ap_device_handler,
)
from utils.aruba_api import ApOrController, get_ap_and_controller_from_airwave
from utils.decorator import single_task

logger = logging.getLogger(__name__)


@shared_task
@single_task(timeout=settings.SYNC_AP_SINGLE_TASK_TIMEOUT)
def sync_ap_and_controller() -> None:
    logger.info("Start to sync up ap & controller")
    ap_list, reached_region = get_ap_and_controller_from_airwave()

    logger.info("Start to filter ap that hostname is mac address or start with 'LAB'")
    loc_net_code_id_map: dict[str, int] = dict(
        Location.objects.filter(region__in=reached_region).values_list("network_code", "id")
    )
    filtered_ap_list = _filter_no_net_code_ap(_filter_hostname_invalid_ap(ap_list), loc_net_code_id_map)

    model_pid_id_map: dict[str, int] = dict(Model.objects.filter(type=Model.DEVICE).values_list("pid", "id"))

    reached_device = Device.objects.filter(location_id__in=list(loc_net_code_id_map.values()))
    (add_dev, update_dev, miss_dev, decomed_dev, ignore_dev) = category_dev(filtered_ap_list, reached_device)

    if miss_dev:
        logger.info(f'{"*" * 40 + "miss device stage" + "*" * 40}')
        miss_ap_device_handler(miss_dev)
    if decomed_dev:
        logger.info(f'{"*" * 40 + "decom device stage" + "*" * 40}')
        decomed_ap_device_handler(decomed_dev)
    if update_dev:
        logger.info(f'{"*" * 40 + "update device stage" + "*" * 40}')
        update_ap_device_handler(update_dev, loc_net_code_id_map, model_pid_id_map)
    if add_dev:
        logger.info(f'{"*" * 40 + "add device stage" + "*" * 40}')
        add_ap_device_handler(add_dev, loc_net_code_id_map, model_pid_id_map)
    if ignore_dev:
        logger.info(f'{"*" * 40 + "ignore device stage" + "*" * 40}')
        ignored_ap_device_handler(ignore_dev)


def _filter_hostname_invalid_ap(before_filter_ap_list: list[ApOrController]) -> list[ApOrController]:
    pattern = re.compile(r"^([0-9A-Fa-f]{2}[:-]){5}([0-9A-Fa-f]{2})$|^LAB", re.I)  # match hostname is mac or LAB
    filtered_ap_list = []
    for device in before_filter_ap_list:
        if not pattern.findall(device.name):
            filtered_ap_list.append(device)
        else:
            logger.info(f"this ap or wlc hostname is {device.name}, that will be filtered!!!")
    return filtered_ap_list


def _filter_no_net_code_ap(
    before_filter_ap_list: list[ApOrController], loc_net_code_id_map: dict[str, int]
) -> list[ApOrController]:
    filtered_ap_list = []
    unmatched_location = []
    for device in before_filter_ap_list:
        if loc_net_code_id_map.get(device.location):
            filtered_ap_list.append(device)
        else:
            unmatched_location.append(device.location)
    if unmatched_location:
        logger.info(
            f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} These locations are not exist in lighthouse, "
            f"so the device under these locations won't add in lighthouse: {set(unmatched_location)}"
        )
    return filtered_ap_list

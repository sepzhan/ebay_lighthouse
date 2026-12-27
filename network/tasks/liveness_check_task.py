import datetime
import logging
from collections import defaultdict

from celery import shared_task
from django.conf import settings
from django.db.models import Q
from django.utils import timezone

from network.consumers import liveness_consumer
from network.models import Device
from utils.alert import create_alert, send_alert
from utils.decorator import single_task
from utils.nbapi import NetBrainHandler

logger = logging.getLogger(__name__)


@shared_task
@single_task(timeout=settings.CHECK_DEVICE_LIVENESS_SINGLE_TASK_TIMEOUT)
def check_device_liveness() -> None:
    # stop not prod device check liveness
    stop_liveness_check_for_not_prod()

    # trigger liveness checking if necessary
    trigger_qapp_to_check_ap_liveness()

    # consume liveness result from mq
    liveness_consumer.run_particular_times_until_no_data(is_recreate_conn=True)

    handle_expire_check_device()

    # set lost device to waiting_check for next round check
    handle_lost_device()


def stop_liveness_check_for_not_prod() -> None:
    stop_liveness_check_dev_qs = Device.objects.filter(~Q(status=Device.PROD), Q(liveness=Device.WAITING_CHECK))
    if stop_liveness_check_dev_qs.exists():
        for dev in stop_liveness_check_dev_qs:
            dev.liveness = Device.UNKNOWN
            dev.liveness_check_start_datetime = None
            dev.cr_type, dev.cr_number = Device.NO_CR, ""
            dev.cr_start_datetime, dev.cr_end_datetime = None, None
            dev.save(
                update_fields=[
                    "liveness",
                    "liveness_check_start_datetime",
                    "cr_number",
                    "cr_type",
                    "cr_start_datetime",
                    "cr_end_datetime",
                ]
            )


def trigger_qapp_to_check_ap_liveness() -> None:
    wlc_name_2_ap_id_mapping = _get_waiting_check_ap()
    qapp_name = settings.QAPP_COLLECT_AP_LIVENESS
    # trigger Qapp
    for wlc_name, ap_id_list in wlc_name_2_ap_id_mapping.items():
        params = {"name": wlc_name}
        task_num = NetBrainHandler.trigger_qapp(qapp_name, params)
        logger.info(f"trigger stub: {qapp_name} send message: {params}, task_id: {task_num}")

        # mark ap which start checking liveness
        _set_ap_liveness_to_checking(ap_id_list)


def _get_waiting_check_ap() -> defaultdict[str, list[int]]:
    waiting_check_aps = Device.objects.filter(dev_class=Device.Aruba_LWAP, liveness=Device.WAITING_CHECK).all()
    wlc_name_2_ap_id_mapping = defaultdict(list)
    wlc_ip_2_wlc_name_mapping: dict[str, str] = {}
    for ap in waiting_check_aps:
        # reduce db select for check the same wlc name
        if (wlc_ip := ap.controller_ip) in wlc_ip_2_wlc_name_mapping:
            wlc_name_2_ap_id_mapping[wlc_ip_2_wlc_name_mapping[wlc_ip]].append(ap.id)
            continue

        wlc_qs = Device.objects.filter(dev_class=Device.Aruba_WLC, mgmt_ip=wlc_ip)
        if wlc_qs.exists():
            wlc = wlc_qs.first()
            assert wlc is not None
            assert wlc.mgmt_ip is not None
            wlc_ip_2_wlc_name_mapping[wlc.mgmt_ip] = wlc.name
            wlc_name_2_ap_id_mapping[wlc.name].append(ap.id)
    return wlc_name_2_ap_id_mapping


def _set_ap_liveness_to_checking(ap_id_list: list[int]) -> None:
    ap_objs = []
    for ap_id in ap_id_list:
        ap_qs = Device.objects.filter(id=ap_id)
        if ap_qs.exists():
            ap_obj = ap_qs.first()
            assert ap_obj is not None
            ap_obj.liveness = Device.CHECKING
            ap_obj.liveness_check_start_datetime = timezone.now()
            ap_objs.append(ap_obj)
    Device.objects.bulk_update(ap_objs, fields=["liveness", "liveness_check_start_datetime"], batch_size=100)


def handle_expire_check_device() -> None:
    expire_check_dev_qs = Device.objects.filter(
        liveness=Device.CHECKING, liveness_check_start_datetime__lte=timezone.now() - datetime.timedelta(minutes=10)
    )
    for dev in expire_check_dev_qs.all():
        dev.cr_type = Device.NO_CR
        dev.cr_start_datetime, dev.cr_end_datetime = None, None
        dev.liveness_check_start_datetime, dev.liveness = None, Device.LOST
        dev.save(
            update_fields=[
                "cr_type",
                "cr_start_datetime",
                "cr_end_datetime",
                "liveness_check_start_datetime",
                "liveness",
            ]
        )
        # for different dev class
        if dev.dev_class == Device.Aruba_LWAP:
            # send alert for con not connect to controller
            text = (
                f"Lighthouse cannot reach out the ap in 10 minutes after Cr expired, "
                f"detail: ap: {dev.name}, CR: {dev.cr_number}"
            )
            tags = {
                "class": "Connectivity",
                "detail": "Lighthouse cannot reach out the device",
            }
            alert = create_alert(text=text, tags=tags, hostname=dev.name)
            send_alert(alert)


def handle_lost_device() -> None:
    Device.objects.filter(liveness=Device.LOST, status=Device.PROD).update(liveness=Device.WAITING_CHECK)

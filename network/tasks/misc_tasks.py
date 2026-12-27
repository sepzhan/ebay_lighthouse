import json
import logging
from datetime import datetime, timedelta

from celery import shared_task
from django.conf import settings
from django.db.models import F, Q
from django.utils import timezone

from network.consumers import device_info_consumer
from network.models import Device, Location, Model, Module, WlcPeer
from network.utils.structures import DeviceClass, DeviceStatus
from utils.aruba_api import get_fetch_wlc_peer_relation, sync_status
from utils.decorator import single_task
from utils.gns_ansible_api import GnsAnsible
from utils.nbapi import fetch_device_table, fetch_module_table

logger = logging.getLogger(__name__)


@shared_task
def update_device_table() -> None:
    device_table = fetch_device_table()
    logger.info(f"fetched device table {len(device_table)} rows")
    if len(device_table) < 1000:
        logger.error("fetched device table too small, stop updating")
        return
    updated_count = 0
    created_count = 0
    writable_fields = [*device_table[0]._fields]
    location_cache: dict[str, Location] = {}
    writable_fields.remove("name")
    for row in device_table:
        location_code = row.name.split("-")[0]
        location = location_cache.get(location_code)
        if location is None:
            location = Location.objects.filter(network_code=location_code).first()
            if location is not None:
                location_cache[row.name] = location
        defaults = dict(zip(row._fields, row))
        if location is not None:
            defaults["location_id"] = location.id
        del defaults["name"]
        obj, created = Device.objects.get_or_create(name=row.name, status=Device.PROD, defaults=defaults)
        if created:
            created_count += 1
            continue
        update_fields = ["last_updated"]
        for field in writable_fields:
            if getattr(row, field) != getattr(obj, field):
                update_fields.append(field)
                setattr(obj, field, getattr(row, field))
        if len(update_fields) > 1:
            updated_count += 1
        obj.save(update_fields=update_fields)
    logger.info(f"created Device count: {created_count}")
    logger.info(f"updated Device count: {updated_count}")


@shared_task(soft_time_limit=3600, time_limit=3630)
def update_module_table() -> None:
    module_table = fetch_module_table()
    logger.info(f"fetched module table {len(module_table)} rows")
    now = datetime.now() - timedelta(seconds=1)
    updated_count = 0
    created_count = 0
    unknown_count = 0
    device_cache: dict[str, Device] = {}
    model_cache: dict[str, Model] = {}
    update_bulk = []
    for row in module_table:
        device = device_cache.get(row.device__name)
        if device is None:
            device = (
                Device.objects.filter(name=row.device__name).exclude(status__in=Device.IGNORED_DEVICE_STATUS).first()
            )
            if device is not None:
                device_cache[row.device__name] = device
        if device is None:
            unknown_count += 1
            continue
        model = model_cache.get(row.model__pid)
        if model is None:
            model, created = Model.objects.get_or_create(pid=row.model__pid, type=Model.MODULE)
            model_cache[row.model__pid] = model
        defaults = {"device_id": device.id, "model_id": model.id, "name": row.name}
        obj, created = Module.objects.get_or_create(serial_number=row.serial_number, defaults=defaults)
        if created:
            created_count += 1
            continue
        if obj.refresh_info(defaults):
            updated_count += 1
        else:
            obj.last_updated = timezone.now()
            update_bulk.append(obj)
    Module.objects.bulk_update(update_bulk, fields=["last_updated"], batch_size=5000)
    missing_count = Module.objects.filter(last_updated__lt=now).update(is_missing=True)
    logger.info(
        f"{Module.__name__} unknown count: {unknown_count}, "
        f"created count: {created_count}, "
        f"updated count: {updated_count}, "
        f"missing count: {missing_count}"
    )


@shared_task
@single_task(timeout=settings.UPDATE_CR_INFO_SINGLE_TASK_TIMEOUT)
def update_cr_info_of_device_table() -> None:
    cr_expired_devices = Device.objects.filter(cr_end_datetime__lte=timezone.now())
    expired_devices = []
    for dev in cr_expired_devices:
        try:
            expired_devices.append(dev.name)
            old_status = dev.status
            if dev.dev_class in [Device.Aruba_LWAP, Device.Aruba_WLC]:
                handle_airewave_when_cr_expire(dev, old_status)
            else:
                dev.cr_number, dev.cr_type = "", Device.NO_CR
                dev.cr_start_datetime, dev.cr_end_datetime = None, None
                update_fields = ["cr_number", "cr_start_datetime", "cr_end_datetime", "cr_type"]
                if old_status == Device.MAINTAIN:
                    dev.status = Device.PROD
                    update_fields.append("status")
                dev.save(update_fields=update_fields)
        except Exception:
            import traceback

            logger.error(
                f"Error happened when blank device {dev.name}"
                f"cr_number and cr_end_time fields! Details:"
                f"{traceback.format_exc()}"
            )

    logger.info(f"device {expired_devices} cr schedule is expired." f"Its cr_number and cr_end_time fields are blanked")


def handle_airewave_when_cr_expire(dev: Device, old_status: DeviceStatus) -> None:
    if dev.liveness == Device.SECONDARY:
        dev.liveness = Device.WAITING_CHECK
    dev.cr_number, dev.cr_type = "", Device.NO_CR
    dev.cr_start_datetime, dev.cr_end_datetime = None, None
    update_fields = ["cr_number", "cr_start_datetime", "cr_end_datetime", "cr_type", "liveness"]

    if old_status == Device.MAINTAIN:
        dev.status = Device.PROD
        update_fields.append("status")

    dev.save(update_fields=update_fields)

    if old_status == Device.MAINTAIN:
        assert dev.location is not None
        sync_status(dev.name, dev.location.region, dev.serial_number, is_maintain=False)


@shared_task
def sync_device_module_status() -> None:
    logger.info("Start to sync up module status by device status")
    records = Module.objects.exclude(status=F("device__status")).values("id", "device__status", "status")
    logger.info(f"Total {len(records)} records need be sync up!")
    for record in records:
        Module.objects.filter(id=record["id"]).update(status=record["device__status"])
    logger.info("Done with sync up module status")


@shared_task
def sync_controller_peer_relation() -> None:
    wlc_2_peer, _ = get_fetch_wlc_peer_relation()
    for wlc, peer in wlc_2_peer.items():
        obj, created = WlcPeer.objects.update_or_create(wlc_name=wlc, defaults={"wlc_name": wlc, "peer_name": peer})
        if created:
            logger.info(f"new WLC peer mapping relation add wlc: {wlc}, peer: {peer}")


@shared_task(soft_time_limit=60 * 15, time_limit=60 * 16)
def sync_device_info() -> None:
    device_info_consumer.run_multiple_times(count=settings.INTERFACE_CONSUME_COUNT, is_recreate_conn=True)


@shared_task
def check_expire_time() -> None:
    def _get_tag(dev_class: DeviceClass) -> str:
        if dev_class in (
            *Device.ROUTER,
            *Device.SWITCH,
            *Device.CYCLADES,
            *Device.ZABBIX_SERVER,
            *Device.UNCLASSIFIED_DEVICE,
        ):
            return settings.NETWORK_EXPIRE_CHECK_EMAIL_SEND_TAG
        if dev_class in (*Device.FIREWALL,):
            return settings.FIREWALL_EXPIRE_CHECK_EMAIL_SEND_TAG
        if dev_class in (*Device.LOAD_BALANCER,):
            return settings.LOAD_BALANCER_EXPIRE_CHECK_EMAIL_SEND_TAG
        if dev_class in (*Device.WIFI,):
            return settings.WIFI_EXPIRE_CHECK_EMAIL_SEND_TAG
        # exception dev_class send as network temporary
        return settings.NETWORK_EXPIRE_CHECK_EMAIL_SEND_TAG

    _today = timezone.localdate
    expire_after_3_months = Q(support_expire_date__gte=_today() + timedelta(days=30 * 3))
    expire_between_1_and_3_months = Q(
        support_expire_date__gte=_today() + timedelta(days=30),
        support_expire_date__lt=_today() + timedelta(days=30 * 3),
    )
    expire_in_1_months = Q(support_expire_date__lt=_today() + timedelta(days=30))
    device_qs = Device.objects.filter(expire_after_3_months)
    if device_qs.exists() and _today().replace(day=1) == _today():
        device_objs = device_qs.only("name", "dev_class", "serial_number", "support_expire_date")
        for device_obj in device_objs:
            tag = _get_tag(device_obj.dev_class)
            logger.warning(
                f"{tag}"
                f"This device support will be expired after 3 month, "
                f"details:hostname: {device_obj.name}, "
                f"serial number: {device_obj.serial_number}, "
                f"support date: {device_obj.support_expire_date}"
            )
    device_qs = Device.objects.filter(expire_between_1_and_3_months)
    if device_qs.exists() and _today().weekday() == 0:
        device_objs = device_qs.only("name", "dev_class", "serial_number", "support_expire_date")
        for device_obj in device_objs:
            tag = _get_tag(device_obj.dev_class)
            logger.warning(
                f"{tag}"
                f"This device support will be expired after 1 month, "
                f"details:hostname: {device_obj.name}, "
                f"serial number: {device_obj.serial_number}, "
                f"support date: {device_obj.support_expire_date}"
            )
    device_qs = Device.objects.filter(expire_in_1_months)
    if device_qs.exists():
        device_objs = device_qs.only("name", "dev_class", "serial_number", "support_expire_date")
        for device_obj in device_objs:
            tag = _get_tag(device_obj.dev_class)
            logger.warning(
                f"{tag}"
                f"This device support will be expired in 1 month, "
                f"details:hostname: {device_obj.name}, "
                f"serial number: {device_obj.serial_number}, "
                f"support date: {device_obj.support_expire_date}"
            )

    # check_module_expire_time
    module_tag = settings.MODULE_EXPIRE_CHECK_EMAIL_SEND_TAG
    module_qs = Module.objects.filter(expire_after_3_months)
    if module_qs.exists() and _today().replace(day=1) == _today():
        module_objs = module_qs.only("name", "serial_number", "support_expire_date")
        for module_obj in module_objs:
            logger.warning(
                f"{module_tag}"
                f"This module support will be expired after 3 month, "
                f"details:hostname: {module_obj.name}, "
                f"serial number: {module_obj.serial_number}, "
                f"support date: {module_obj.support_expire_date}"
            )
    module_qs = Module.objects.filter(expire_between_1_and_3_months)
    if module_qs.exists() and _today().weekday() == 0:
        module_objs = module_qs.only("name", "serial_number", "support_expire_date")
        for module_obj in module_objs:
            logger.warning(
                f"{module_tag}"
                f"This module support will be expired after 1 month, "
                f"details:hostname: {module_obj.name}, "
                f"serial number: {module_obj.serial_number}, "
                f"support date: {module_obj.support_expire_date}"
            )
    module_qs = Module.objects.filter(expire_in_1_months)
    if module_qs.exists():
        module_objs = module_qs.only("name", "serial_number", "support_expire_date")
        for module_obj in module_objs:
            logger.warning(
                f"{module_tag}"
                f"This module support will be expired in 1 month, "
                f"details:hostname: {module_obj.name}, "
                f"serial number: {module_obj.serial_number}, "
                f"support date: {module_obj.support_expire_date}"
            )


@shared_task()
def change_downlink_ap_status_to_maintain(dev_name: str) -> None:
    qs = Device.objects.filter(uplink_hostname=dev_name, dev_class=Device.Aruba_LWAP, status=Device.MAINTAIN)
    if not qs.exists():
        logger.info(f"device: {dev_name} no downlink ap!")
    aps = qs.all()
    for ap in aps:
        try:
            assert ap.location is not None
            sync_status(ap.name, ap.location.region, ap.serial_number, is_maintain=False)
        except Exception:
            import traceback

            logger.error(f"SSH set ap {ap.name} status to Prod failed, " f"Details: {traceback.format_exc()}")
            # todo: send alert
        else:
            ap.status = Device.PROD
            ap.liveness = Device.WAITING_CHECK
            ap.save(update_fields=["status", "liveness"])
            logger.info(f"ap: {dev_name} status to prod!")
            logger.info(f"ap: {dev_name} status to prod!")


@shared_task
def auto_retrieve_palo_alto() -> None:
    gns_ansible = GnsAnsible()
    gns_ansible.redis.delete(settings.TASK_LIST_KEY)  # Empty redis to prevent overflow caused by too much data daily

    device_result = Device.objects.filter(dev_class=Device.Palo_Alto_Firewall, status=Device.PROD).values(
        "name", "tags__name"
    )
    for device in device_result:
        hostname, tag = device["name"], device["tags__name"]
        gns_ansible.redis.delete(f"retry_count:firewall:{hostname}")
        body = {"hostname": hostname, "tag": tag}
        task_id = gns_ansible.trigger_auto_retrieve_palo_alto(body)
        data = json.dumps({"hostname": hostname, "tag": tag, "task_id": task_id})
        gns_ansible.redis.rpush(settings.TASK_LIST_KEY, data)
        gns_ansible.redis.set(f"retry_count:firewall:{hostname}", 0)

    logger.info(
        f"We have {len(device_result)} devices, and we have {gns_ansible.redis.llen(settings.TASK_LIST_KEY)} tasks"
    )


@shared_task
def get_auto_retrieve_result() -> None:
    gns_ansible = GnsAnsible()
    length_of_task = gns_ansible.redis.llen(settings.TASK_LIST_KEY)
    for _ in range(length_of_task):
        task_info_bytes = gns_ansible.redis.lpop(settings.TASK_LIST_KEY)
        task_info_str = task_info_bytes.decode("UTF-8")
        task_info_dict = json.loads(task_info_str)
        hostname, tag, task_id = task_info_dict["hostname"], task_info_dict["tag"], task_info_dict["task_id"]

        response = gns_ansible.get_task_result(task_id)
        assert response is not None
        state = response["state"]
        method_of_state = {
            "PENDING": gns_ansible.handle_auto_retrieve_when_pending,
            "FAILURE": gns_ansible.handle_auto_retrieve_when_failure,
            "SUCCESS": gns_ansible.handle_auto_retrieve_when_success,
        }
        if state in method_of_state:
            method_of_state[state](response, hostname, task_id, tag=tag)
        else:
            logger.error(
                f"device hostname: {hostname}, gns-ansible task: {task_id} has a unknown issue, details:\n"
                f"{response}"
            )


@shared_task
def sync_airwave_device_status(device_name: str, device_region: str, serial_number: str, is_maintain: bool) -> None:
    sync_status(device_name, device_region, serial_number, is_maintain)

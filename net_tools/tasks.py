import datetime
import logging

from celery import shared_task
from django.conf import settings

# CR
from django.utils import timezone

from alert.consumer.consumers.consumer import NO_DATA
from network.models import Device
from utils.clearpass_api import ClearPassHandler
from utils.decorator import single_task

from .consumer import ArpTableConsumer, interface_table_consumer, mac_table_consumer
from .models import ClearPassGroupNameToOwner, EndpointOwner, InterfaceBase

logger = logging.getLogger(__name__)


# @shared_task
# def interface_data_product():
#     # trigger qapp to send interface data into MQ
#     qapp_name = ""
#     inputs = {}
#     try:
#         NetBrainHandler.trigger_qapp(qapp_name, inputs)
#     except Exception:
#         logger.error(f'failed to trigger qapp {qapp_name} to collect data')
#     logger.info(f'start to trigger qapp {qapp_name} to collect data')


@shared_task
def interface_consume() -> None:
    # consume data from MQ
    interface_table_consumer.run_multiple_times(count=settings.INTERFACE_CONSUME_COUNT, is_recreate_conn=True)


@shared_task(soft_time_limit=60 * 15, time_limit=60 * 16)
def endpoint_consume() -> None:
    mac_table_consumer.run_multiple_times(count=settings.ENDPOINT_CONSUME_COUNT, is_recreate_conn=True)


@shared_task(soft_time_limit=60 * 30, time_limit=60 * 30)
def endpoint_owner_search_consume(is_head: bool = True) -> None:
    if is_head:
        logger.info(
            "This is the first endpoint owner search consumer task triggered daily, "
            "we will set all endpoint data from SmartIt, legacy table and unknown to expire"
        )
        EndpointOwner.objects.filter(
            platform__in=[EndpointOwner.SMARTIT, EndpointOwner.LEGACYTABLE, EndpointOwner.UNKNOWN]
        ).update(is_expired=True)

    arp_table_consumer = ArpTableConsumer()
    data = arp_table_consumer.run_once()
    if NO_DATA != data:
        task = endpoint_owner_search_consume.apply_async(kwargs={"is_head": False})
        logger.info(f"Now task: endpoint_owner_search_consume is running, task_id: {task.id}")
    else:
        logger.info(
            "This is the last endpoint owner search consumer task triggered daily, "
            "we will delete all still expired data from SmartIt, legacy table and unknown endpoints"
        )
        # delete all expired data
        EndpointOwner.objects.filter(
            is_expired=True, platform__in=[EndpointOwner.SMARTIT, EndpointOwner.LEGACYTABLE, EndpointOwner.UNKNOWN]
        ).delete()


@shared_task
def update_cr_info_of_interfacebase_table() -> None:
    datetime_now = timezone.now()
    cr_expired_interfaces = InterfaceBase.objects.filter(cr_end_datetime__lte=datetime_now)
    expired_interfaces = []
    for interface in cr_expired_interfaces:
        try:
            expired_interfaces.append(interface.name)
            # update cr in lighthouse
            interface.cr_number = ""
            interface.cr_end_datetime = None
            interface.is_maintain = False
            update_fields = ["cr_number", "cr_end_datetime", "is_maintain", "last_updated"]
            interface.save(update_fields=update_fields)

        except Exception:
            import traceback

            logger.error(
                f"Error happened when blank interface {interface.name}"
                f"cr_number and cr_end_time fields! Details:"
                f"{traceback.format_exc()}"
            )

    logger.info(
        f"interface {expired_interfaces} cr schedule is expired." f"Its cr_number and cr_end_time fields are blanked"
    )


@shared_task
def del_useless_interface_of_interfacebase_table() -> None:
    time_expire_interfaces = InterfaceBase.objects.filter(
        last_updated__lte=(timezone.now() - datetime.timedelta(days=1)), is_maintain=False
    )
    del_interfaces = []
    for interface in time_expire_interfaces:
        del_interfaces.append(interface.name)
        interface.delete()
    if del_interfaces:
        logger.info(f"interfaces {del_interfaces} was last updated a day ago,so delete these interfaces")


@shared_task(soft_time_limit=3600 * 2, time_limit=3600 * 2)
def update_endpoint_info_from_clearpass() -> None:
    logger.info("Before start sync, we will set all endpoint data from ClearPass to expire, and then do update!")
    EndpointOwner.objects.filter(platform=EndpointOwner.CLEARPASS).update(is_expired=True)
    devices = Device.objects.filter(dev_class__in=Device.SWITCH, status__in=(Device.PROD, Device.MAINTAIN))
    group_list = ClearPassGroupNameToOwner.objects.all().values_list("group_name", "support_DL")
    group_name_to_support_dl = dict(group_list)

    all_device_endpoint_info, no_associated_devices, updated_devices = ClearPassHandler.get_endpoint_infos(
        devices, group_name_to_support_dl
    )
    EndpointOwner.do_update_for_clearpass(all_device_endpoint_info)
    logger.info("After finished sync, we will delete all still expired data from ClearPass endpoints")
    EndpointOwner.objects.filter(is_expired=True, platform=EndpointOwner.CLEARPASS).delete()
    logger.info(f"{len(no_associated_devices)} has no associated endpoint, which are {no_associated_devices}")
    logger.info(f"{len(updated_devices)} has update endpoint owner, which are {updated_devices}")
    logger.info("Update all endpoint info from ClearPass is successfully.")

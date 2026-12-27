import os
import typing
from datetime import timedelta
from logging.config import dictConfig

from celery import Celery
from celery.schedules import crontab
from celery.signals import setup_logging
from django.conf import settings

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "lighthouse.settings")
app = Celery("lighthouse")
app.config_from_object("django.conf:settings", namespace="CELERY")
app.conf.task_default_queue = "lighthouse-celery"
app.conf.beat_schedule = {
    "update_cr_info_of_device_table": {
        "task": "network.tasks.misc_tasks.update_cr_info_of_device_table",
        "schedule": timedelta(seconds=15),
    },
    "update_cr_info_of_interfacebase_table": {
        "task": "net_tools.tasks.update_cr_info_of_interfacebase_table",
        "schedule": timedelta(seconds=15),
    },
    "sync_device_module_status": {
        "task": "network.tasks.misc_tasks.sync_device_module_status",
        "schedule": crontab(hour=1, minute=0),
    },
    "archive_events": {"task": "alert.tasks.archive_events", "schedule": timedelta(minutes=10)},
    "clean_expire_data_for_lighthouse_history": {
        "task": "alert.tasks.clean_expire_data_for_lighthouse_history",
        "schedule": crontab(hour=3, minute=0),
    },
    "clean_expire_data_for_suppression_alerts": {
        "task": "alert.tasks.clean_expire_data_for_suppression_alerts",
        "schedule": crontab(hour=3, minute=5),
    },
    "sync_interface": {"task": "net_tools.tasks.interface_consume", "schedule": timedelta(seconds=30)},
    "sync_endpoint": {"task": "net_tools.tasks.endpoint_consume", "schedule": timedelta(seconds=30)},
    "sync_device_info": {"task": "network.tasks.misc_tasks.sync_device_info", "schedule": timedelta(seconds=10)},
    "check_expire_time": {"task": "network.tasks.misc_tasks.check_expire_time", "schedule": crontab(hour=0, minute=1)},
    "check_device_liveness": {
        "task": "network.tasks.liveness_check_task.check_device_liveness",
        "schedule": timedelta(minutes=1),
    },
    "del_useless_interface_of_interfacebase_table": {
        "task": "net_tools.tasks.del_useless_interface_of_interfacebase_table",
        "schedule": crontab(hour=2, minute=0),
    },
    "firewall_auto_retrieve": {
        "task": "network.tasks.misc_tasks.auto_retrieve_palo_alto",
        "schedule": crontab(hour=0, minute=0),
    },
    "get_auto_retrieve_result": {
        "task": "network.tasks.misc_tasks.get_auto_retrieve_result",
        "schedule": timedelta(hours=1),
    },
    "endpoint_update_from_ClearPass": {
        "task": "net_tools.tasks.update_endpoint_info_from_clearpass",
        "schedule": crontab(hour=1, minute=0),
    },
    "sync_endpoint_arp_table": {
        "task": "net_tools.tasks.endpoint_owner_search_consume",
        "schedule": crontab(hour=3, minute=0),
    },
    "sync_incident_ticket_number": {
        "task": "alert.tasks.sync_incident_ticket_number",
        "schedule": timedelta(seconds=15),
    },
}

if os.environ.get("kv_env") == "production":
    app.conf.beat_schedule["sync_ap_and_controller"] = {
        "task": "network.tasks.sync_ap_task.sync_ap_and_controller",
        "schedule": crontab(hour=0, minute=10),
    }
    app.conf.beat_schedule["update_module_table"] = {
        "task": "network.tasks.misc_tasks.update_module_table",
        "schedule": crontab(hour=6, minute=0),
    }


@typing.no_type_check
@setup_logging.connect
def config_loggers(*args, **kwargs):
    dictConfig(settings.LOGGING)


app.autodiscover_tasks()

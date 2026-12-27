import csv
import logging
import os
import uuid

from django.conf import settings
from gns_api.netbrain import NetBrain

from common.simple_objects import DeviceRow, ModuleRow

logger = logging.getLogger(__name__)


def fetch_device_table() -> list[DeviceRow]:
    # todo: replace http call
    table = []
    with open("./Device.csv") as f:
        csv_reader = csv.reader(f)
        next(csv_reader)
        for row in csv_reader:
            table.append(DeviceRow(row[0].lower(), row[1], row[3], row[5], row[6], row[7], row[8]))
    return table


def fetch_module_table() -> list[ModuleRow]:
    table = []
    for table_name in settings.NB_MODULE_TABLES:
        for row in NetBrain.read_qapp_result_table(table_name):
            _row = ModuleRow(*row)
            if not _row.serial_number:
                continue
            row = ModuleRow(*[str(data) for data in row])
            table.append(row)
    return table


class NetBrainHandler:
    netbrain = NetBrain()

    @classmethod
    def trigger_qapp(cls, action_name: str, params: dict[str, str]) -> str:
        if os.environ["kv_env"] == "production":
            qapp_suffix = "Prod"
        else:
            qapp_suffix = "Dev"
        current_stub_name = "-".join([action_name, qapp_suffix])
        params = dict(**params, env=os.environ["env"].lower())
        body = cls.netbrain.get_body(
            stub_name=current_stub_name, device=str(uuid.uuid4()), triggered_by="Netbrain", params=params
        )
        task_num = cls.netbrain.trigger_stub(body)
        logger.info(f"trigger stub: {current_stub_name} send message: {params}")
        return task_num

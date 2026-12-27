import json
import logging
from typing import Any

from django.db.models import Model
from django.forms.models import model_to_dict

from network.models import Device, DeviceOperationHistory
from network.utils.operation_record import record_device_operation

logger = logging.getLogger(__name__)


def pre_save_receiver(instance: Device, **kwargs: Any) -> None:
    # print update info log only if it is the update/patch(instance keep `pk`)
    if (pk := instance.__dict__.get("id")) and (old_instance := instance.__class__.objects.filter(pk=pk).first()):
        old_instance_dict = old_instance.to_dict()
        new_instance_dict = instance.to_dict()
        update_fields = {k: v for k, v in new_instance_dict.items() if old_instance_dict[k] != new_instance_dict[k]}
        if not update_fields:
            return
        log_msg = f"device id:{pk}, update fields: {update_fields}"
        logger.info(log_msg)
        operation_history = {
            "old": old_instance_dict,
            "new": new_instance_dict,
            "change": list(update_fields.keys()),
            "detail": log_msg,
        }
        record_device_operation(
            old_instance.id,
            old_instance.name,
            old_instance.serial_number,
            DeviceOperationHistory.UPDATE,
            json.dumps(operation_history),
        )


def post_save_receiver(instance: Device, **kwargs: Any) -> None:
    if kwargs.get("created"):
        operation_history = {"old": None, "new": instance.to_dict(), "change": None, "detail": "add one record"}
        logger.info(f"add one record: {instance.to_dict()}")
        record_device_operation(
            instance.id,
            instance.name,
            instance.serial_number,
            DeviceOperationHistory.ADD,
            json.dumps(operation_history),
        )


def post_delete_receiver(instance: Device, **kwargs: Any) -> None:
    operation_history = {"old": instance.to_dict(), "new": None, "change": None, "detail": "delete one record"}
    log_msg = f"delete data in DB: {instance.to_dict()}"
    logger.info(log_msg)
    record_device_operation(
        instance.id, instance.name, instance.serial_number, DeviceOperationHistory.DELETE, json.dumps(operation_history)
    )


def m2m_changed_receiver(pk_set: list[int], instance: Device, **kwargs: dict[str, Any]) -> None:
    _to_instances = []
    for pk in pk_set:
        model = Model.objects.filter(pk=pk).first()
        assert isinstance(model, Model)
        _to_instances.append(model_to_dict(model))
    if kwargs["action"] == "post_add":
        log_msg = (
            f"{instance.__class__.__name__}: {instance.id} add connections with --> "
            f"{_to_instances.__class__.__name__}: {_to_instances}"
        )
    elif kwargs["action"] == "post_remove":
        log_msg = (
            f"{instance.__class__.__name__}: {instance.id} cut connections with -/-> "
            f"{_to_instances.__class__.__name__}: {_to_instances}"
        )
    else:
        return
    operation_history = {"old": None, "new": None, "change": None, "detail": "delete one record"}
    logger.info(log_msg)
    record_device_operation(
        instance.id,
        instance.name,
        instance.serial_number,
        DeviceOperationHistory.M2M_CHANGE,
        json.dumps(operation_history),
    )

import logging

from common.middleware import get_current_user
from network.models import DeviceOperationHistory

logger = logging.getLogger(__name__)


def record_device_operation(dev_id: int, dev_name: str, dev_sn: str, operation: str, log_msg: str) -> None:
    DeviceOperationHistory.objects.create(
        dev_id=dev_id,
        dev_name=dev_name,
        serial_number=dev_sn,
        operation=operation,
        operation_history=log_msg,
        user=get_current_user(),
    )

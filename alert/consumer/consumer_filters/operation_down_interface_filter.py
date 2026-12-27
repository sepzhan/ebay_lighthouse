import logging
from typing import Any

from alert.consumer.consumer_filters.filter import Filter
from alert.utils.structures import Alert
from net_tools.models import InterfaceBase
from net_tools.utils.parse_tools import get_lh_interface

logger = logging.getLogger(__name__)


class OperationDownInterfaceFilter(Filter[Alert]):
    def filter(self, alert: Alert, **kwargs: Any) -> Alert | None:
        if alert["brief"] == "HW Status:DOM Power not good":
            lh_interface_name_list = get_lh_interface(alert["extra"])
            if not lh_interface_name_list:
                return alert
            interface_qs = InterfaceBase.objects.filter(
                device_name=alert["device"].hostname, name__in=lh_interface_name_list
            ).values("name", "op_status")
            if not interface_qs:
                return alert
            if len(interface_qs) != 1:
                logger.error(
                    f'{alert["device"].hostname}--{lh_interface_name_list} have multiple results，Please check the database'
                )
                return alert
            if not interface_qs.get()["op_status"]:
                logger.info(
                    f'alert:{alert} is from device:{alert["device"].hostname} '
                    f"which interface operation status is down, "
                    f"so ignore this alert."
                )
                return None
        return alert

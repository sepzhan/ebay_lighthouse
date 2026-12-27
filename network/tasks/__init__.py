from .liveness_check_task import check_device_liveness
from .misc_tasks import (
    auto_retrieve_palo_alto,
    change_downlink_ap_status_to_maintain,
    check_expire_time,
    get_auto_retrieve_result,
    handle_airewave_when_cr_expire,
    sync_airwave_device_status,
    sync_controller_peer_relation,
    sync_device_info,
    sync_device_module_status,
    update_cr_info_of_device_table,
    update_device_table,
    update_module_table,
)
from .sync_ap_task import sync_ap_and_controller

from network.models import Device

FROM_NETBRAIN = "from_netbrain"
FROM_ZABBIX = "from_zabbix"

VALID_TOGETHER_EXIST_ERROR = "valid_together_exist_error"
SELF_HEALING_EVENT_SOURCE_NAME = "self-healing"
ZABBIX_SOURCE_NAME = "zabbix"
NETBRAIN_SOURCE_NAME = "netbrain"
LIGHTHOUSE_SOURCE_NAME = "lighthouse"
IGNORED_DEVICE_STATUS = [Device.DECOM, Device.DISPOSE]
ALERT_STATUS = [RECOVERED, NOT_RECOVERED] = ["0", "1"]

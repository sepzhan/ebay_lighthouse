from typing import Literal, TypedDict


class LocationTagDict(TypedDict):
    name: str
    description: str


class DeviceTagDict(TypedDict):
    name: str
    description: str


class DeviceDict(TypedDict):
    # location_id: Optional[int]
    dev_class: str
    name: str
    mgmt_ip: str
    status: str
    # device_model_id: int
    serial_number: str
    vendor: str
    firmware_version: str
    mgmt_mac: str


DeviceStatus = Literal["pre_prod", "prod", "maintain", "decom", "dispose"]
RouterClass = Literal["Cisco Router", "Juniper Router", "SP Managed Router", "Cisco IOS XR"]

SwitchClass = Literal[
    "Cisco IOS Switch",
    "Cisco Catalyst Switch",
    "Arista Switch",
    "Cisco Nexus Switch",
]
FirewallClass = Literal[
    "Palo Alto Firewall",
]
LoadBalancerClass = Literal["F5 Load Balancer"]
CycladesClass = Literal["Cyclades", "End System"]
WifiClass = Literal["Aruba LWAP", "Aruba WLC", "Airwave Server", "Cape Sensor"]

UnclassifiedDeviceClass = Literal["Unclassified Device"]
ZabbixServerClass = Literal["Zabbix Server"]
AudioCodesClass = Literal["AudioCodes"]

DeviceClass = Literal[
    RouterClass,
    SwitchClass,
    FirewallClass,
    LoadBalancerClass,
    CycladesClass,
    WifiClass,
    UnclassifiedDeviceClass,
    ZabbixServerClass,
    AudioCodesClass,
]


class ApInfoListItem(TypedDict):
    ap_name: str
    controller_ip: str


class ApControllerInfo(TypedDict):
    ap_info: list[ApInfoListItem]
    controller_name: str
    ap_count: int
    category: str


class ApSwitchListItem(TypedDict):
    ap_name: str
    switch_name: str
    switch_port: str


class ApSwitchInfo(TypedDict):
    controller_name: str
    ap_switch_list: list[ApSwitchListItem]
    category: str


class ApStatusListItem(TypedDict):
    name: str
    status: str


class ApLivenessResult(TypedDict):
    ap_status: list[ApStatusListItem]
    category: str

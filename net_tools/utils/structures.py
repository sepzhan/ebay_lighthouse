from __future__ import annotations

from typing import Literal, TypedDict

PortStatus = Literal[1, 2, 3]
Platform = Literal["ClearPass", "SmartIT", "LegacyTable", "Unknown", "IPAM"]


class Interface(TypedDict):
    name: str
    description: str
    mac_addr: str
    ip_addr: str | None
    op_status: bool
    ad_status: bool
    layer: str | None
    module: str | None
    type: str
    l2_type: str | None
    speed: str | None
    duplex: str | None
    location: str
    vlan: list[str] | None
    vlan_list: list[str] | None
    status: str
    mac: str
    ip: str
    config_speed: str
    config_duplex: str


class InterfaceData(TypedDict):
    dev_name: str
    interfaces: list[Interface]
    update_flag: PortStatus


SourceInterfaceData = TypedDict(
    "SourceInterfaceData",
    {"devName": str, "interface-table": list[Interface], "update_flag": PortStatus, "device_type": str},
)

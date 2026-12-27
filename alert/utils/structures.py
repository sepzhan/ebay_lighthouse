from __future__ import annotations

import datetime
from collections import defaultdict, namedtuple
from typing import TYPE_CHECKING, Any, Literal, TypedDict

from django.db.models.query import QuerySet

from utils.structure import DeviceDataDict

if TYPE_CHECKING:
    from ..models import EventTag

Device = namedtuple(
    "Device", ["id", "network_code", "hostname", "device_status", "type", "model", "mgmt_ip", "controller_name"]
)

OperationStatus = Literal[
    "received", "self-healing", "unack", "acked", "troubleshooting", "RCD", "resolved", "closed", "workflow"
]

FlowResultStatus = Literal["no_result", "error", "timeout", "cancelled", "done"]

Severity = Literal["harmless", "minor", "warning", "critical"]

RecoveredStatus = Literal["yes", "no", "nfl", "flapping"]

AlertStatus = Literal["0", "1"]

ConsoleCategory = Literal["netops", "netsec_console", "vpn_console"]

CRType = Literal["Incident", "Forgot to set maintain"]


class FlowOperationItem(TypedDict):
    user: str
    operation: FlowResultStatus
    time: str


class OperationItem(TypedDict):
    user: str
    operation: OperationStatus
    time: str


class OperationInfo(TypedDict):
    operation_history: list[OperationItem]
    last_operator: str


class OriginalAlert(TypedDict):
    device: Device
    severity: Severity
    message: str
    brief: str
    console: str
    alert_source: str
    time: datetime.datetime
    recovered: RecoveredStatus
    extra: str
    tags: list[EventTag] | QuerySet[EventTag]
    related_interfaces: str


class Alert(TypedDict):
    device: Device
    severity: Severity
    message: str
    brief: str
    console: str
    alert_source: str
    time: datetime.datetime
    recovered: RecoveredStatus
    extra: str
    tags: list[EventTag] | QuerySet[EventTag]
    original_alert: OriginalAlert
    original_message: MessageFromDiffPlatform
    related_interfaces: str


class EventResult(TypedDict):
    from_: str
    event_id: int
    flow_result_status: FlowResultStatus


class IncidentTicketInfoDict(TypedDict):
    short_description: str
    description: str
    state: str
    requester: str
    reported_by: str
    assignment_group: str
    assigned_to: str
    incident_class: str
    category: str
    cat: str
    type: str
    subtype: str
    cis: list[str]
    workstream: str


class EventDataDict(TypedDict):
    id: int
    network_code: str
    hostname: str
    device_status: str
    console: str
    alert_source: str
    brief: str
    extra: str
    first_alert_time: datetime.datetime
    last_alert_time: datetime.datetime
    alerts: list[Alert]
    severity: str
    recovered: str
    message: str
    operation_status: str
    flow_result_status: str
    last_operator: str
    operation_history: list[OperationItem]
    note: str
    ack_time_cost: int
    respond_time_cost: int
    troubleshooting_time_cost: int
    rcd_time_cost: int
    self_healing_time_cost: int
    incident_ticket_no: str
    incident_ticket_t_id: str
    tags: list[EventTag]


class TypeSubTypeDict(TypedDict):
    type: str | None
    sub_type: str | None


Suffix2TypeDict = TypedDict(
    "Suffix2TypeDict",
    {
        "-br": TypeSubTypeDict,
        "-er": TypeSubTypeDict,
        "-wr": TypeSubTypeDict,
        "-ca": TypeSubTypeDict,
        "-da": TypeSubTypeDict,
        "-cd": TypeSubTypeDict,
        "-dd": TypeSubTypeDict,
        "-cc": TypeSubTypeDict,
        "-lc": TypeSubTypeDict,
        "-dc": TypeSubTypeDict,
        "-a": TypeSubTypeDict,
        "-b": TypeSubTypeDict,
        "-westeu": TypeSubTypeDict,
        "-eastus": TypeSubTypeDict,
    },
)

MessageFromDiffPlatform = TypedDict(
    "MessageFromDiffPlatform",
    {
        "status": str,
        "from": str,
        "description": str,
        "tags": dict[str, Any],
        "ip": str,
        "hostname": str,
        "send_to": str,
        "from_zabbix": str,
        "create_time": float,
        "generateTime": str,
        "text": str,
        "severity": str,
        "platform": str,
        "from_host": str,
        "variable": str,
    },
)

AlertFromLighthouse = TypedDict(
    "AlertFromLighthouse",
    {
        "status": str,
        "from": str,
        "text": str,
        "tags": dict[str, Any],
        "hostname": str,
        "create_time": float,
        "severity": str,
    },
)


class EventToDict(TypedDict):
    hostname: str
    interface: str
    brief: str
    message: str
    id: int


class ApUptimeInfo(TypedDict):
    ap_name: str
    uptime: int


class Wlc2ApUptimeInfo(TypedDict):
    controller_name: str
    ap_uptime_list: list[ApUptimeInfo]
    timestamp: int
    category: str


class UptimeAndTimestamp(TypedDict):
    uptime: int
    timestamp: int


ApUptimeMappingCache = defaultdict[Any, defaultdict[Any, list[Any]]]

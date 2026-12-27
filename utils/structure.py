from typing import Any, Literal, TypedDict, TypeVar

T = TypeVar("T")
ResponseState = Literal["PENDING", "FAILURE", "SUCCESS"]
GeneralReturnData = dict[str, Any]
ListStr = list[str]


class DeviceDataDict(TypedDict):
    id: int
    name: str
    dev_class: str
    model: str


DictStrAny = dict[str, Any]

LighthouseFlowPathDict = TypedDict("LighthouseFlowPathDict", {"flow-run": str, "event_type": str})


class LighthouseFlowDict(TypedDict):
    host: str
    path: LighthouseFlowPathDict


class ResponseData(TypedDict):
    state: ResponseState
    result: dict[str, str] | None
    traceback: str | None


class EmailParamsDict(TypedDict):
    cr_number: str
    event_table_content: str


class EndpointInfoDict(TypedDict):
    switch_port: str
    port_description: str
    port_status: bool
    endpoint_type: str
    endpoint_owner: str
    endpoint_name: str
    endpoint_mac: str
    endpoint_ip: str | None


class FullEndpointInfoDict(TypedDict):
    device_name: str
    switch_port: str
    port_description: str
    port_status: bool
    endpoint_type: str
    endpoint_owner: str
    endpoint_name: str
    endpoint_mac: str
    endpoint_ip: str
    platform: str


class EndpointInfoClearPassDict(TypedDict):
    device_name: str
    endpoint_list: list[EndpointInfoDict]


class EndpointMacOwnerDict(TypedDict):
    endpoint_mac: str
    endpoint_ip: str
    endpoint_name: str
    endpoint_owner: str
    endpoint_type: str
    platform: str


class EndpointInfoNetBrainDict(TypedDict):
    endpoint_mac: str
    endpoint_list: list[FullEndpointInfoDict]


EndpointSearchAccelerator = dict[str, dict[str, dict[str, dict[str, dict[str, dict[str, dict[str | None, int]]]]]]]

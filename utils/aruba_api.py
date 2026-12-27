from __future__ import annotations

import logging
import xml.etree.ElementTree as ET
from collections import defaultdict
from typing import Callable, NamedTuple, TypedDict

import requests
from django.conf import settings
from drf_extension.cache_tool import get_cache, set_cache
from retry import retry

from network.models import Device
from network.utils.exception import RegionCanNotReach
from utils.exception import MissDeviceInfo
from utils.parser import get_cookies_from_session
from utils.ssh import RemoteClient

logger = logging.getLogger(__name__)

HEADERS = {"Content-Type": "application/x-www-form-urlencoded", "Cache-Control": "no-cache"}
dev_class_map = {"thin_ap": Device.Aruba_LWAP, "controller": Device.Aruba_WLC}
ap_mapping: dict[str, tuple[str, Callable[[str], str]]] = {
    "location": ("name", lambda x: x.split("-")[0]),
    "dev_class": ("device_category", lambda x: dev_class_map[x]),
    "name": ("name", lambda x: x),
    "mgmt_ip": ("lan_ip", lambda x: x),
    "model": ("model", lambda x: x),
    "serial_number": ("serial_number", lambda x: x),
    "vendor": ("mfgr", lambda x: x),
    "firmware_version": ("firmware", lambda x: x),
    "mgmt_mac": ("lan_mac", lambda x: x),
}


class ApOrController(NamedTuple):
    location: str
    dev_class: str
    name: str
    mgmt_ip: str
    model: str
    serial_number: str
    vendor: str
    firmware_version: str
    mgmt_mac: str


class DeviceNameSN(TypedDict):
    name: str
    serial_number: str


def get_session(uri: str) -> requests.Session:
    session = requests.Session()
    cookie = get_cache(f"cookies:{uri}")
    # if session expires less than 30 minutes, then apply a new one
    if (cookie is None) or ((cookie["expires"] - 60 * 30) < 0):
        data = f"credential_0={settings.AIRWAVE_USER}&credential_1={settings.AIRWAVE_PASSWD}&destination=/&login=Log In"
        login_resp = session.post(f"https://{uri}/LOGIN", headers=HEADERS, data=data, verify=False)
        if not login_resp.ok:
            login_resp.raise_for_status()
        # ap server only has one cookie
        cookie = get_cookies_from_session(session)[0]
        set_cache(key=f"cookie:{uri}", value=cookie, timeout=cookie["expires"])
    session.cookies.set(
        cookie["name"], cookie["value"], domain=cookie["domain"], path=cookie["path"]
    )  # type: ignore[no-untyped-call]
    return session


@retry(RegionCanNotReach, tries=settings.AIRWAVE_RETRY_TIMES, delay=settings.AIRWAVE_DELAY_SECONDS)
def fetch_ap_list(uri: str) -> list[ApOrController]:
    try:
        response = get_session(uri).get(f"https://{uri}/ap_list.xml", headers=HEADERS, verify=False)
        if not response.ok:
            response.raise_for_status()
    except Exception as exc:
        import traceback

        raise RegionCanNotReach(traceback.format_exc()) from exc

    tree = ET.fromstring(response.content)
    # tree = ET.fromstring(response)
    ap_and_controller_list = []

    for i in tree.iter(tag="ap"):
        device_category = i.find("device_category")
        if device_category is not None and device_category.text not in ["controller", "thin_ap"]:
            continue
        attrs = []
        try:
            for v in ap_mapping.values():
                ele = i.find(v[0])
                if (ele is None) or (ele.text is None):
                    raise MissDeviceInfo(f"{v[0]} is miss")
                attrs.append(v[1](ele.text))
            ap_or_controller = ApOrController(*attrs)
        except Exception:
            import traceback

            device_name_ele = i.find("name")
            assert device_name_ele is not None
            logger.error(f"device: {device_name_ele.text}, details: {traceback.format_exc()}")
            continue
        ap_and_controller_list.append(ap_or_controller)

    return ap_and_controller_list


def _get_text_or_default(element: ET.Element | None, default: str) -> str:
    return element.text if element is not None and element.text is not None else default


@retry(RegionCanNotReach, tries=settings.AIRWAVE_RETRY_TIMES, delay=settings.AIRWAVE_DELAY_SECONDS)
def fetch_wlc_peer_relation(uri: str) -> dict[str, str]:
    response = get_device_info_from_airwave_server(uri)

    tree = ET.fromstring(response.content)

    folder_2_wlc_peers = defaultdict(set)
    for i in tree.iter(tag="ap"):
        device_category = i.find("device_category")
        if device_category is not None and device_category.text == "controller":
            _folder_name = _get_text_or_default(i.find("folder"), "unknown folder")
            _wlc_name = _get_text_or_default(i.find("name"), "unknown wlc")
            folder_2_wlc_peers[_folder_name].add(_wlc_name) if _wlc_name not in settings.AIRWAVE_MM else None

    wlc_2_peer = {}
    for peers in folder_2_wlc_peers.values():
        _wlcs = list(peers)
        if len(peers) < 2:
            logger.error(f"{settings.WLC_PEER_SYNC_EMAIL_SEND_TAG} can not find WLC peer for {_wlcs[0]}")
            continue
        if len(peers) > 2:
            logger.error(f"{settings.WLC_PEER_SYNC_EMAIL_SEND_TAG} WLC peers amount > 2, wlc: {_wlcs}")

        wlc_2_peer[_wlcs[0]] = _wlcs[1] if _wlcs[1] is not None else "unknown wlc"
        wlc_2_peer[_wlcs[1]] = _wlcs[0] if _wlcs[0] is not None else "unknown wlc"

    return wlc_2_peer


def get_device_info_from_airwave_server(uri: str) -> requests.Response:
    try:
        response = get_session(uri).get(f"https://{uri}/ap_list.xml", headers=HEADERS, verify=False)
        if not response.ok:
            response.raise_for_status()
    except Exception:
        import traceback

        raise RegionCanNotReach(traceback.format_exc())
    return response


def sync_status(device_name: str, device_region: str, serial_number: str, is_maintain: int | bool) -> None:
    is_maintain = 1 if is_maintain else 0
    cmd = settings.AIRWAVE_DB_UPDATE_CMD.format(is_maintain=is_maintain, serial_number=serial_number)

    with RemoteClient(
        host=get_airwave_host_by_region(device_region),
        user=settings.AIRWAVE_DB_SERVER_USER,
        password=settings.AIRWAVE_DB_SERVER_PSSWORD,
    ) as client:
        client.execute_commands([cmd])

    old_status = Device.PROD if is_maintain else Device.MAINTAIN
    new_status = Device.MAINTAIN if is_maintain else Device.PROD

    logger.info(
        f"Airwave device： {device_name},"
        f"serial_number: {serial_number} is set to '{new_status}' or its CR is expired,"
        f"Change it's status from {old_status} to {new_status} in lighthouse "
        f"inventory and airwave server already."
    )


def get_ap_and_controller_from_airwave() -> tuple[list[ApOrController], list[str]]:
    ap_list, reached_region = [], []
    region_mapping = settings.AIRWAVE_REGION_URI_MAP
    for region, uri in region_mapping.items():
        try:
            dev_list = fetch_ap_list(uri)
            reached_region.append(region)
        except RegionCanNotReach as err:
            logger.error(
                f"{settings.WIFI_SYNC_EMAIL_SEND_TAG} Can not fetch data from region: {region}, details: {err}"
            )
            dev_list = []
        ap_list.extend(dev_list)
    return ap_list, reached_region


def get_fetch_wlc_peer_relation() -> tuple[dict[str, str], list[str]]:
    wlc_2_peer, reached_region = {}, []
    region_mapping = settings.AIRWAVE_REGION_URI_MAP
    for region, uri in region_mapping.items():
        try:
            _wlc_2_peer = fetch_wlc_peer_relation(uri)
            reached_region.append(region)
        except RegionCanNotReach as err:
            logger.error(
                f"{settings.WLC_PEER_SYNC_EMAIL_SEND_TAG} Can not fetch data from region: {region}, details: {err}"
            )
            _wlc_2_peer = {}
        wlc_2_peer.update(_wlc_2_peer)
    return wlc_2_peer, reached_region


def get_airwave_host_by_region(region: str) -> str:
    region = region.lower()
    assert region in settings.AIRWAVE_REGION_URI_MAP, (
        f"region: {region} of airwave device is not in " f"{settings.AIRWAVE_REGION_URI_MAP.keys()}"
    )
    return settings.AIRWAVE_REGION_URI_MAP[region]

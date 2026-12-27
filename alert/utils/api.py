import logging

import cachetools.func
import requests
from django.conf import settings
from drf_extension.auth import OauthClient

from ..utils.const import IGNORED_DEVICE_STATUS
from ..utils.structures import Device

logger = logging.getLogger(__name__)


@cachetools.func.ttl_cache(maxsize=settings.CACHE_MAXSIZE, ttl=settings.CACHE_TIMEOUT)
def fetch_device(
    *,
    hostname: str | None = None,
    mgmt_ip: str | None = None,
    states: tuple[str, ...] | None = None,
    dev_classes: tuple[str, ...] | None = None,
) -> Device | None:
    url = f"{settings.INVENTORY_HOST}{settings.FETCH_DEVICE_URL}"
    headers = {"Authorization": f"Bearer {OauthClient().get_access_token()}"}
    params: dict[str, str | int] = {}
    if hostname:
        params["name"] = hostname
    else:
        assert mgmt_ip is not None
        params["mgmt_ip"] = mgmt_ip
    params["pageSize"] = 1000
    if states:
        params["status__in"] = ",".join(states)
    if dev_classes:
        params["dev_class__in"] = ",".join(dev_classes)
    try:
        resp = requests.get(url, headers=headers, params=params, verify=False, timeout=settings.COMMON_REQUESTS_TIMEOUT)
    except requests.RequestException:
        logger.error(f"call inventory api failed, url: {url}, " f"headers: {headers}, params: {params}")
        raise
    resp.raise_for_status()
    for result in resp.json()["results"]:
        if result["status"] in IGNORED_DEVICE_STATUS:
            continue
        return Device(
            result["id"],
            result["location__network_code"] or "",
            result["name"],
            result["status"],
            result["dev_class"],
            result["device_model__pid"],
            result["mgmt_ip"],
            result["controller_name"],
        )

from __future__ import annotations

import logging
import time
from collections import defaultdict
from typing import TYPE_CHECKING, Any

from django.conf import settings
from django.core.cache import cache
from django.db import transaction

from alert.models import TemporaryAlert
from alert.utils.structures import ApUptimeMappingCache, Wlc2ApUptimeInfo
from network.pipeline import BasePipeline

logger = logging.getLogger(__name__)


class ApUptimePipeline(BasePipeline):
    def __init__(self) -> None:
        self.mapping_cache: ApUptimeMappingCache = {}  # type: ignore

    def load_mapping_cache(self, mapping_cache: ApUptimeMappingCache) -> None:
        self.mapping_cache = mapping_cache

    def do_parse(self, info: Any) -> Any:
        res = {"controller_name": info["controller_name"], "timestamp": info["timestamp"], "ap_uptime_list": []}
        for i in info["ap_uptime_list"]:
            if i["status"] == "down":
                res["ap_uptime_list"].append({"ap_name": i["ap_name"], "uptime": 0})
                continue
            if i["uptime"] < 60 * 10:
                res["ap_uptime_list"].append({"ap_name": i["ap_name"], "uptime": i["uptime"]})
        return res

    def do_handle(self, info: Wlc2ApUptimeInfo) -> None:
        timestamp = info["timestamp"]

        if not (ap_2_alerts := self.mapping_cache[info["controller_name"]]):
            # logger.info(f"[AP UPTIME CHECK] Receive ap uptime info from Netbrain, but no ap alert for {wlc}")
            return

        current_wlc_verifying_aps = list(ap_2_alerts.keys())

        self._handle_current_wlc_issue_ap(ap_2_alerts, info, current_wlc_verifying_aps, timestamp)

        self._handle_current_wlc_other_ap(ap_2_alerts, current_wlc_verifying_aps, timestamp)

    @staticmethod
    def _handle_current_wlc_other_ap(
        ap_2_alerts: defaultdict[Any, list[TemporaryAlert]], current_wlc_verifying_aps: list[str], timestamp: int
    ) -> None:
        for current_wlc_verifying_ap in current_wlc_verifying_aps:
            current_other_ap_verifying_alerts = ap_2_alerts[current_wlc_verifying_ap]
            for alert in current_other_ap_verifying_alerts:
                if alert.request_at > timestamp:  # type: ignore[operator]
                    continue
                alert.change_status(TemporaryAlert.INVALIDATED)

    def _handle_current_wlc_issue_ap(
        self,
        ap_2_alerts: defaultdict[Any, list[TemporaryAlert]],
        ap_controller_info: Wlc2ApUptimeInfo,
        current_wlc_verifying_aps: list[str],
        timestamp: int,
    ) -> None:
        for ap_uptime_info in ap_controller_info["ap_uptime_list"]:
            issue_ap = ap_uptime_info["ap_name"]
            uptime = ap_uptime_info["uptime"]
            cache.set(
                f"{settings.AP_UPTIME_PREFIX}:{issue_ap}",
                1,
                10 * 60 - uptime,
            )

            if not (issue_ap_verifying_alerts := ap_2_alerts[issue_ap]):
                continue

            for alert in issue_ap_verifying_alerts:
                if alert.request_at > timestamp:  # type: ignore[operator]
                    logger.info(
                        f"[AP UPTIME CHECK] Receive ap uptime info from Netbrain is out of date for "
                        f"current alert. current alert request at {alert.request_at}, "
                        f"ap uptime info timestamp {timestamp}"
                    )
                    continue
                alert.change_status(TemporaryAlert.VALIDATED)

                if issue_ap in current_wlc_verifying_aps:
                    current_wlc_verifying_aps.remove(issue_ap)

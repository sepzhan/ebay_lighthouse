import datetime
import logging
from collections import defaultdict
from typing import TYPE_CHECKING

from celery import shared_task
from django.conf import settings
from django.core.cache import cache
from django.db.models import QuerySet
from django.utils import timezone

from alert.consumers import ApUptimeConsumer
from alert.models import TemporaryAlert
from alert.pipeline import ApUptimePipeline
from utils.common import get_peer_wlc
from utils.decorator import single_task
from utils.nbapi import NetBrainHandler

if TYPE_CHECKING:
    from alert.consumer.consumers.alert_consumer import AlertConsumer

logger = logging.getLogger(__name__)


def do_verify_in_cache(current_unverified_alerts: list[TemporaryAlert]) -> list[TemporaryAlert]:
    unverified_alerts = []
    # avoiding circle invoking
    for current_unverified_alert in current_unverified_alerts:
        loaded_alert = current_unverified_alert.load_alert()
        ap = loaded_alert["device"].hostname
        if cache.get(f"{settings.AP_UPTIME_PREFIX}:{ap}"):
            logger.info(f"ap: {ap} uptime info is not expired in cache, will change status to validated")
            current_unverified_alert.change_status(TemporaryAlert.VALIDATED)
            continue
        unverified_alerts.append(current_unverified_alert)
    return unverified_alerts


def request_async_verify(need_to_verify_alerts: list[TemporaryAlert]) -> None:
    need_to_request_wlc = set()
    current_timestamp = int(datetime.datetime.now().timestamp())
    for need_to_verify_alert in need_to_verify_alerts:
        loaded_alert = need_to_verify_alert.load_alert()
        wlc = loaded_alert["device"].controller_name
        if not wlc:
            logger.error(f"failed to get wlc name from alert: {loaded_alert}, will send alert into console")
            need_to_verify_alert.change_status(TemporaryAlert.VALIDATED)
            continue

        need_to_verify_alert.verifying_record(current_timestamp)

        need_to_request_wlc.add(wlc)
        if peer_wlc := get_peer_wlc(wlc):
            need_to_request_wlc.add(peer_wlc)

    for wlc in need_to_request_wlc:
        try:
            inputs = {"controller_name": wlc, "timestamp": current_timestamp}
            NetBrainHandler.trigger_qapp(settings.CHECK_AP_UPTIME_QAPP_NAME, inputs)
        except Exception as exp:
            logger.error(
                f"failed to trigger qapp {settings.CHECK_AP_UPTIME_QAPP_NAME} to collect data when request "
                f"ap up time from wlc: {wlc}, details: {exp}"
            )
            continue


def handle_async_verify(current_verifying_alerts: list[TemporaryAlert]) -> None:
    if not current_verifying_alerts:
        return

    wlc_2_ap_2_alert: defaultdict[str, defaultdict[str, list[TemporaryAlert]]] = defaultdict(lambda: defaultdict(list))
    for current_verifying_alert in current_verifying_alerts:
        loaded_alert = current_verifying_alert.load_alert()
        controller = loaded_alert["device"].controller_name
        wlc_2_ap_2_alert[controller][loaded_alert["device"].hostname].append(current_verifying_alert)

    ap_uptime_consumer = ApUptimeConsumer(wlc_2_ap_2_alert)

    ap_uptime_consumer.install_pipeline("ap_uptime", ApUptimePipeline())
    consume_times = len(wlc_2_ap_2_alert.keys()) + 10
    ap_uptime_consumer.run_multiple_times(count=consume_times, is_recreate_conn=True)


def classify_alerts(
    ap_alerts: QuerySet[TemporaryAlert],  # pylint: disable=unsubscriptable-object
) -> tuple[list[TemporaryAlert], list[TemporaryAlert], list[TemporaryAlert]]:
    current_unverified_alerts, current_verifying_alerts, timeout_alerts = [], [], []
    for ap_alert in ap_alerts:
        if ap_alert.status == TemporaryAlert.VERIFYING:
            past_seconds = int(datetime.datetime.now().timestamp()) - ap_alert.request_at  # type: ignore[operator]
            if past_seconds > settings.AP_UPTIME_VERIFY_TIMEOUT:
                timeout_alerts.append(ap_alert)
                continue
            current_verifying_alerts.append(ap_alert)
            continue
        if ap_alert.status == TemporaryAlert.UNVERIFIED:
            current_unverified_alerts.append(ap_alert)
    return current_unverified_alerts, current_verifying_alerts, timeout_alerts


@shared_task
@single_task(timeout=settings.VERIFY_AP_DOWN_ALERT_SINGLE_TASK_TIMEOUT)
def verify_alerts() -> None:
    # fetch both unverified and verifying alerts here, to keep current state data
    # incase last async response data influence current request alert
    ap_alerts = TemporaryAlert.objects.filter(
        type=settings.AP_DOWN_ALERT_TYPE, status__in=[TemporaryAlert.UNVERIFIED, TemporaryAlert.VERIFYING]
    ).all()

    current_unverified_alerts, current_verifying_alerts, timeout_alerts = classify_alerts(ap_alerts)

    unverified_alerts = do_verify_in_cache(current_unverified_alerts)

    handle_timeout_alert(timeout_alerts)

    # avoiding current request_async_verify requested data return too fast that will be consumed by handle_async_verify
    # run handle_async_verify first, and then request_async_verify
    handle_async_verify(current_verifying_alerts)

    request_async_verify(unverified_alerts)

    handle_verified_alert()

    _remove_expired_records()


def handle_verified_alert() -> None:
    from ..consumer.consumers.alert_consumer import AlertConsumer

    alert_consumer = AlertConsumer()
    for alert in TemporaryAlert.objects.filter(
        type=settings.AP_DOWN_ALERT_TYPE, status__in=[TemporaryAlert.VALIDATED, TemporaryAlert.TIMEOUT]
    ):
        loaded_alert = alert.load_alert()
        alert_consumer.handle_alert(loaded_alert)
        alert.change_status(TemporaryAlert.HANDLED)


def handle_timeout_alert(timeout_alerts: list[TemporaryAlert]) -> None:
    for alert in timeout_alerts:
        alert.change_status(TemporaryAlert.TIMEOUT)


def _remove_expired_records() -> None:
    one_week_ago = timezone.now() - datetime.timedelta(weeks=1)
    TemporaryAlert.objects.filter(
        type=settings.AP_DOWN_ALERT_TYPE,
        status__in=[TemporaryAlert.INVALIDATED, TemporaryAlert.HANDLED],
        last_updated_at__lt=one_week_ago,
    ).delete()

"""
This file serves as a repository for simple or straightforward Celery tasks that don't warrant
their own separate modules. The idea behind consolidating these tasks into a single file is to
keep the project structure clean and to avoid over-complicating the directory layout with
numerous files for tasks that are essentially uncomplicated.

Tasks in this file are typically those that execute basic operations or utilities, do not
require complex business logic, and are not part of larger workflows.

The naming convention and organization within this file should aim for clarity and ease
of maintenance. Each task should be accompanied by comments that explain its purpose
and any non-obvious implementation details.
"""

import datetime
import json
import logging

from celery import shared_task
from django.conf import settings
from django.db.models import Q
from django.utils import timezone
from django_redis import get_redis_connection
from gns_api.exception import IncidentTicketNumberIsNotCorrect
from gns_api.snow import SNow

from utils.atom_api import AtomHandler

from ..models import AlertMuteRule, ArchivedAlert, ArchivedEvent, Event
from ..utils.structures import EventToDict

logger = logging.getLogger(__name__)


@shared_task
def archive_events() -> None:
    filter_condition = ~Q(Q(incident_ticket_no="") & ~Q(incident_ticket_t_id=""))
    for event in Event.objects.filter(
        filter_condition,
        operation_status__in=[Event.CLOSED, Event.RESOLVED],
        last_alert_time__lte=(timezone.now() - datetime.timedelta(minutes=10)),
    ):
        eid = event.id
        ArchivedEvent.archive_event(event)
        logger.info(f"archived event {eid}")


@shared_task
def clean_expire_data_for_lighthouse_history() -> None:
    for archived_event in ArchivedEvent.objects.filter(
        last_alert_time__lte=(timezone.now() - datetime.timedelta(days=settings.LIGHTHOUSE_HISTORY_EXPIRE))
    ):
        archived_alert = ArchivedAlert.objects.filter(event=archived_event.id)
        logger.info(
            f"archived event {archived_event.id} is more than 3 years, we will clean the event and related to the alert"
        )
        archived_event.delete()
        archived_alert.delete()


@shared_task
def clean_expire_data_for_suppression_alerts() -> None:
    for alert in AlertMuteRule.objects.filter(
        expire_datetime__lte=(timezone.now() - datetime.timedelta(days=settings.SUPPRESSION_ALERTS_EXPIRE))
    ):
        logger.info(f"suppression alert {alert.id} is more than 14 days, we will clean the alert")
        alert.delete()


@shared_task
def atom_send_email(cr_number: str, event_list: list[EventToDict], coordinator: str) -> None:
    AtomHandler.send_email(
        email_type=settings.NOTE_ROOT_CAUSE_SET_MAINTAIN_REMINDER_EMAIL,
        cr_number=cr_number,
        event_list=event_list,
        email_receivers=[
            f"{coordinator}@ebay.com",
        ],
        email_bcc=settings.GNS_API_SETTINGS["ATOM"]["email_bcc"],
        subject_content=settings.GNS_API_SETTINGS["ATOM"]["email_subject"],
    )


@shared_task
def sync_incident_ticket_number() -> None:
    redis = get_redis_connection()
    incident_ticket_event_info = redis.hgetall(settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO)

    for tid, e_data in incident_ticket_event_info.items():
        transaction_id = tid.decode("utf-8")
        event_data = json.loads(e_data.decode("utf-8"))
        event_id, create_ticket_time = next(iter(event_data.items()), (0, datetime.datetime.now().timestamp()))

        current_datetime = datetime.datetime.now().timestamp()
        gap_days = (current_datetime - create_ticket_time) / (60 * 60 * 24)

        if gap_days > 7:
            redis.hdel(settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO, transaction_id)
            logger.info(f"transaction_id {transaction_id} has exceeded 7 days since creation. Removed from Redis.")
            continue

        logger.info(f"Fetching incident ticket number for event: {event_id}, transaction_id: {transaction_id}")

        try:
            event = Event.objects.filter(id=event_id).first()
            if not event:
                redis.hdel(settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO, transaction_id)
                logger.error(f"Event with id: {event_id} not found. Removed from Redis.")
                continue

            incident_ticket_no = SNow().get_incident_ticket_number(
                f"x_ebay_message_bus_msb_transaction_id={transaction_id}"
            )
        except IncidentTicketNumberIsNotCorrect:
            logger.warning(f"Unable to fetch incident ticket number for transaction_id: {transaction_id}")
            continue

        event.incident_ticket_no = incident_ticket_no
        event.save(update_fields=["incident_ticket_no"])

        redis.hset(settings.SNOW_INCIDENT_TICKET_INFO, transaction_id, incident_ticket_no)
        redis.hdel(settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO, transaction_id)

        logger.info(
            f"Successfully fetched incident ticket number for event: {event_id}, incident_ticket_no: {incident_ticket_no}"
        )


@shared_task
def append_incident_tid_number_mapping_redis(mappings: dict[str, str]) -> None:
    redis = get_redis_connection()
    for transaction_id, incident_ticket_no in mappings.items():
        redis.hset(settings.SNOW_INCIDENT_TICKET_INFO, transaction_id, incident_ticket_no)
        logger.info(f"Appended incident ticket number mapping to Redis: {transaction_id} -> {incident_ticket_no}")

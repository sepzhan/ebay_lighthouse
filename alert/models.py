from __future__ import annotations

import datetime
import json
import logging
from typing import get_args, overload

from dateutil import parser as dt_parser
from django.conf import settings
from django.db import models, transaction
from django.db.models import Q
from django.db.models.query import QuerySet
from django.utils import timezone
from django_mysql.models import JSONField

from .utils.structures import Alert as AlertType
from .utils.structures import (
    ConsoleCategory,
    CRType,
    Device,
    EventToDict,
    FlowOperationItem,
    FlowResultStatus,
    OperationInfo,
    OperationItem,
    OperationStatus,
    RecoveredStatus,
    Severity,
)

logger = logging.getLogger(__name__)


class TemporaryAlert(models.Model):
    UNVERIFIED, VERIFYING, VALIDATED, INVALIDATED, TIMEOUT, HANDLED = (
        "Unverified",
        "Verifying",
        "Validated",
        "Invalidated",
        "Timeout",
        "Handled",
    )
    status_choices = [
        (UNVERIFIED, "Unverified"),
        (VERIFYING, "Verifying"),
        (VALIDATED, "Validated"),
        (INVALIDATED, "Invalidated"),
        (TIMEOUT, "Timeout"),
        (HANDLED, "Handled"),
    ]

    alert = JSONField()
    type = models.CharField(max_length=255)
    request_at = models.IntegerField(null=True, default=None)
    created_at = models.DateTimeField(auto_now_add=True)
    last_updated_at = models.DateTimeField(auto_now=True)
    status = models.CharField(choices=status_choices, max_length=255, default=UNVERIFIED)

    @classmethod
    def add_unverified_alert(cls, alert: AlertType) -> None:
        alert["time"] = alert["time"].isoformat()  # type: ignore[typeddict-item]
        alert["original_alert"]["time"] = alert["original_alert"]["time"].isoformat()  # type: ignore[typeddict-item]
        _alert = json.loads(json.dumps(alert))

        cls.objects.create(alert=_alert, type=alert["brief"])
        logger.info(f"alert: {json.dumps(alert)} need to be verified, will keep in temporary alert table first")

    def load_alert(self) -> AlertType:
        # pylint: disable=undefined-variable, unsupported-assignment-operation, unsubscriptable-object
        self.alert["device"] = Device(*self.alert["device"])
        if isinstance(self.alert["time"], str):
            self.alert["time"] = datetime.datetime.fromisoformat(self.alert["time"])
        if isinstance(self.alert["original_alert"]["time"], str):
            self.alert["original_alert"]["time"] = datetime.datetime.fromisoformat(self.alert["original_alert"]["time"])
        # pylint: disable=undefined-variable, unsupported-assignment-operation, unsubscriptable-object

        return AlertType(**self.alert)  # type: ignore[misc]  # pylint: disable=not-a-mapping

    def verifying_record(self, current_timestamp: int) -> None:
        self.request_at = current_timestamp
        self.status = self.VERIFYING
        self.save(update_fields=["status", "request_at", "last_updated_at"])

    def change_status(self, status: str) -> None:
        self.status = status
        self.save(update_fields=["status", "last_updated_at"])


class Event(models.Model):
    UNCLASSIFIED = "Unclassified"
    SEVERITY_GROUP = HARMLESS, MINOR, WARNING, CRITICAL = get_args(Severity)
    severity_choices = [(severity, severity) for severity in SEVERITY_GROUP]
    RECOVERED_STATUS_GROUP = RECOVERED, NOT_RECOVERED, NO_FURTHER_LOG, FLAPPING = get_args(RecoveredStatus)
    recovered_choices = [
        (recovered_status, recovered_status if recovered_status != "nfl" else "no further log")
        for recovered_status in RECOVERED_STATUS_GROUP
    ]
    operation_status_set = (
        RECEIVED,
        SELF_HEALING,
        UNACK,
        ACKED,
        TROUBLESHOOTING,
        RCD,
        RESOLVED,
        CLOSED,
        WORKFLOW,
    ) = get_args(OperationStatus)
    operation_status_choices = [
        (RECEIVED, "received"),
        (SELF_HEALING, "self-healing"),
        (UNACK, "unack"),
        (ACKED, "acked"),
        (TROUBLESHOOTING, "troubleshooting"),
        (RCD, "root cause determined"),
        (RESOLVED, "resolved"),
        (CLOSED, "closed"),
        (WORKFLOW, "workflow"),
    ]
    next_operation_state_mapping = {
        RECEIVED: [SELF_HEALING, UNACK, WORKFLOW],
        SELF_HEALING: [UNACK, RESOLVED],
        UNACK: [ACKED, TROUBLESHOOTING],
        ACKED: [TROUBLESHOOTING, RESOLVED],
        TROUBLESHOOTING: [RCD, RESOLVED],
        RCD: [TROUBLESHOOTING, RESOLVED],
        RESOLVED: [],
        CLOSED: [],
        WORKFLOW: [],
    }
    operation_time_cost_mapping = {
        (UNACK, ACKED): "ack_time_cost",
        (ACKED, TROUBLESHOOTING): "respond_time_cost",
        (ACKED, RESOLVED): "troubleshooting_time_cost",
        (UNACK, TROUBLESHOOTING): "ack_time_cost",
        (TROUBLESHOOTING, RCD): "troubleshooting_time_cost",
        (RCD, TROUBLESHOOTING): "rcd_time_cost",
        (TROUBLESHOOTING, RESOLVED): "troubleshooting_time_cost",
        (RCD, RESOLVED): "rcd_time_cost",
        (SELF_HEALING, UNACK): "self_healing_time_cost",
        (SELF_HEALING, RESOLVED): "self_healing_time_cost",
    }
    (NO_RESULT, ERROR, TIMEOUT, CANCELLED, DONE) = get_args(FlowResultStatus)
    ABNORMAL_STATES = [ERROR, TIMEOUT, CANCELLED]
    flow_result_status_choices = [
        (NO_RESULT, "no_result"),
        (ERROR, "error"),
        (TIMEOUT, "timeout"),
        (CANCELLED, "cancelled"),
        (DONE, "done"),
    ]
    next_flow_result_status_mapping = {
        NO_RESULT: [ERROR, TIMEOUT, CANCELLED, DONE],
        ERROR: [],
        TIMEOUT: [],
        CANCELLED: [],
        DONE: [],
    }

    (NETOPS, NETSEC, GPVPN) = get_args(ConsoleCategory)
    console_choices = [
        (NETOPS, "NetOps Console"),
        (NETSEC, "FW/LB Console"),
        (GPVPN, "GPVPN Console"),
    ]

    network_code = models.CharField(max_length=32, default="")
    hostname = models.CharField(max_length=64)
    device_status = models.CharField(max_length=16)
    console = models.CharField(max_length=32, choices=console_choices)
    alert_source = models.CharField(max_length=32)
    brief = models.CharField(max_length=256, verbose_name="alert type")
    extra = models.CharField(max_length=64)
    first_alert_time = models.DateTimeField()
    last_alert_time = models.DateTimeField()
    alerts = JSONField()
    severity = models.CharField(choices=severity_choices, max_length=32)
    recovered = models.CharField(max_length=32, choices=recovered_choices, default=NOT_RECOVERED)
    message = models.TextField()
    operation_status = models.CharField(choices=operation_status_choices, max_length=32, default=RECEIVED)
    flow_result_status = models.CharField(choices=flow_result_status_choices, max_length=32, default=NO_RESULT)
    last_operator = models.CharField(max_length=32, null=True)
    operation_history = JSONField(default=list)
    note = models.TextField(default="")
    ack_time_cost = models.IntegerField(default=0)
    respond_time_cost = models.IntegerField(default=0)
    troubleshooting_time_cost = models.IntegerField(default=0)
    rcd_time_cost = models.IntegerField(default=0)
    self_healing_time_cost = models.IntegerField(default=0)
    incident_ticket_no = models.CharField(max_length=32, default="")
    incident_ticket_t_id = models.CharField(max_length=64, default="")
    tags = models.ManyToManyField("EventTag", related_name="events")

    class Meta:
        ordering = ["-last_alert_time"]

    @property
    def last_operation_time(self) -> None | datetime.datetime:
        """compare with original data in case the operation that
        modify operation_history field before this functio"""
        event = Event.objects.get(id=self.id)
        if event.operation_history is not None and len(event.operation_history) > 0:
            t_str = event.operation_history[-1]["time"]
            return dt_parser.parse(t_str)
        return None

    def exceed_time_interval(self, alert: AlertType) -> bool:
        return self.last_alert_time + datetime.timedelta(minutes=10) < alert["time"]

    @classmethod
    def get_or_create_by_alert(cls, alert: AlertType) -> Event:
        known_class = ~Q(brief=cls.UNCLASSIFIED)
        same_event_class = Q(hostname=alert["device"].hostname, brief=alert["brief"], extra=alert["extra"])
        not_resolved = ~Q(operation_status=cls.RESOLVED)
        condition = Q(known_class, same_event_class, not_resolved)
        event = cls.objects.filter(condition).order_by("-first_alert_time").first()

        if event:
            event = cls.handle_alert_when_event_exist(alert, event)
        else:
            # event doesn't exists
            event = cls.create_new_event(alert)
        return event

    @classmethod
    def handle_alert_when_event_exist(cls, alert: AlertType, event: Event) -> Event:
        is_event_not_harmless = event.severity != cls.HARMLESS
        is_event_and_alert_all_harmless = alert["severity"].lower() == cls.HARMLESS and event.severity == cls.HARMLESS
        if is_event_and_alert_all_harmless or is_event_not_harmless:
            with transaction.atomic():
                Alert.create_new_alert(alert, event)
                event.update_event_by_alert(alert)
                if ExtendEventInfo.objects.filter(event_id=event.id):
                    ExtendEventInfo.update_extendeventinfo(alert, event)
                else:
                    ExtendEventInfo.create_new_extendeventinfo(alert, event)
        else:
            event = cls.create_new_event(alert)
            if ExtendEventInfo.objects.filter(event_id=event.id):
                ExtendEventInfo.update_extendeventinfo(alert, event)
            else:
                ExtendEventInfo.create_new_extendeventinfo(alert, event)
        return event

    @classmethod
    def finish_last_event_and_create_new_event(cls, alert: AlertType, event: Event) -> Event:
        event.recovered = cls.NO_FURTHER_LOG
        event.save(update_fields=["recovered"])
        event = cls.create_new_event(alert)
        return event

    @property
    def alert_count(self) -> int:
        if isinstance(self.alerts[-1], int):  # pylint: disable=unsubscriptable-object
            return self.alerts[-1]  # pylint: disable=unsubscriptable-object
        return len(self.alerts)

    def _set_alert_count(self, alert_count: int) -> None:
        if isinstance(self.alerts[-1], int):  # pylint: disable=unsubscriptable-object
            self.alerts[-1] = alert_count  # pylint: disable=unsupported-assignment-operation
        else:
            self.alerts.append(alert_count)  # pylint: disable=no-member

    def update_event_by_alert(self, alert: AlertType) -> None:
        update_fields = ["alerts", "last_alert_time"]
        recovered_is_flapping = self.recovered == self.RECOVERED and alert["recovered"] == self.NOT_RECOVERED
        recovered_not_flapping = self.recovered == self.NOT_RECOVERED and alert["recovered"] == self.RECOVERED
        if recovered_is_flapping:
            self.recovered = self.FLAPPING
            update_fields.append("recovered")
        elif recovered_not_flapping:
            self.recovered = self.RECOVERED
            update_fields.append("recovered")
        self.last_alert_time = alert["time"]
        alert_count = Alert.objects.filter(event_id=self.id).count()
        self._set_alert_count(alert_count)
        self.save(update_fields=update_fields)

    @classmethod
    def create_new_event(cls, alert: AlertType) -> Event:
        """
        create new event
        create new alert
        set foreignkey from event to alerts
        """
        device = alert["device"]
        event = cls(
            hostname=device.hostname,
            network_code=device.network_code,
            device_status=device.device_status,
            brief=alert["brief"],
            console=alert["console"],
            alert_source=alert["alert_source"],
            severity=alert["severity"].lower(),
            message=alert["message"],
            operation_history=[],
            extra=alert["extra"],
            first_alert_time=alert["time"],
            last_alert_time=alert["time"],
            recovered=alert["recovered"],
            alerts=[1],
        )
        if alert["severity"] == cls.HARMLESS:
            event.operation_status = cls.CLOSED
            event.last_operator = settings.OPERATOR_NAME
            event.operation_history = [
                {"user": settings.OPERATOR_NAME, "operation": cls.CLOSED, "time": timezone.now().isoformat()}
            ]
        with transaction.atomic():
            event.save()
            Alert.create_new_alert(alert, event)
            ExtendEventInfo.create_new_extendeventinfo(alert, event)
            event.tags.set(alert["tags"])
        return event

    def operation_is_allowed(self, operation: OperationStatus) -> bool:
        allowed_next_states = self.next_operation_state_mapping[self.operation_status]
        return operation in allowed_next_states

    def flow_result_status_is_allowed(self, next_flow_result_status: FlowResultStatus) -> bool:
        allowed_next_flow_result_status = self.next_flow_result_status_mapping[self.flow_result_status]
        return next_flow_result_status in allowed_next_flow_result_status

    def get_new_operation_info(self, user: str, next_operation: OperationStatus) -> OperationInfo:
        operation_history = self.get_operation_history(next_operation, user)
        return {"operation_history": operation_history, "last_operator": user}

    @overload
    def get_operation_history(self, next_operation: FlowResultStatus, user: str) -> list[FlowOperationItem]:
        ...

    @overload
    def get_operation_history(self, next_operation: OperationStatus, user: str) -> list[OperationItem]:
        ...

    def get_operation_history(
        self, next_operation: OperationStatus | FlowResultStatus, user: str
    ) -> list[OperationItem] | list[FlowOperationItem]:
        time_record = timezone.now().isoformat()
        new_operation = {"user": user, "operation": next_operation, "time": time_record}
        operation_history = (self.operation_history or [])[:]
        if not operation_history and next_operation == self.TROUBLESHOOTING:
            extra_acked_operation = {"user": user, "operation": self.ACKED, "time": time_record}
            operation_history.append(extra_acked_operation)
        operation_history.append(new_operation)
        return operation_history

    def get_time_cost_info(self, next_operation: OperationStatus) -> dict[str, int]:
        time_cost_field = self.operation_time_cost_mapping[(self.operation_status, next_operation)]
        time_cost = self.calculate_time_cost(time_cost_field)
        return {time_cost_field: time_cost}

    def calculate_time_cost(self, time_cost_field: str) -> int:
        base_time_cost = getattr(self, time_cost_field) or 0
        last_operation_time = self.last_operation_time or self.first_alert_time
        current_time_cost = int((timezone.now() - last_operation_time).total_seconds())
        time_cost = base_time_cost + current_time_cost
        return time_cost

    @property
    def is_first_alert(self) -> bool:
        # check count of alert belong the event is or not 1
        return Alert.objects.filter(event_id=self.id).count() == 1

    def change_event_status(self, next_operation: OperationStatus) -> None:
        if self.operation_is_allowed(next_operation):
            self.operation_status = next_operation
            self.save(update_fields=["operation_status"])

    def set_incident_ticket_no(self, incident_ticket_no: str) -> None:
        self.incident_ticket_no = incident_ticket_no
        self.save(update_fields=["incident_ticket_no"])

    def set_incident_ticket_t_id(self, incident_ticket_t_id: str) -> None:
        self.incident_ticket_t_id = incident_ticket_t_id
        self.save(update_fields=["incident_ticket_t_id"])

    def is_handled_by_flow(self) -> bool:
        if self.operation_status != self.SELF_HEALING and self.flow_result_status != self.NO_RESULT:
            return True
        return False

    def email_event_to_dict(self) -> EventToDict:
        return {
            "hostname": self.hostname,
            "interface": self.extendeventinfo.related_interfaces if hasattr(self, "extendeventinfo") else "",
            "brief": self.brief,
            "message": self.message,
            "id": self.id,
        }


class ArchivedEvent(models.Model):
    network_code = models.CharField(max_length=32, default="")
    hostname = models.CharField(max_length=32)
    device_status = models.CharField(max_length=16)
    console = models.CharField(max_length=32)
    alert_source = models.CharField(max_length=32)
    brief = models.CharField(max_length=256, verbose_name="alert type")
    extra = models.CharField(max_length=64)
    first_alert_time = models.DateTimeField()
    last_alert_time = models.DateTimeField()
    alerts = JSONField()
    severity = models.CharField(choices=Event.severity_choices, max_length=32)
    recovered = models.CharField(max_length=32, choices=Event.recovered_choices)
    message = models.TextField()
    operation_status = models.CharField(choices=Event.operation_status_choices, max_length=32)
    flow_result_status = models.CharField(choices=Event.flow_result_status_choices, max_length=32)
    last_operator = models.CharField(max_length=32, null=True)
    operation_history = JSONField(default=list)
    note = models.TextField(default="")
    ack_time_cost = models.IntegerField(default=0)
    respond_time_cost = models.IntegerField(default=0)
    troubleshooting_time_cost = models.IntegerField(default=0)
    rcd_time_cost = models.IntegerField(default=0)
    self_healing_time_cost = models.IntegerField(default=0)
    incident_ticket_no = models.CharField(max_length=32, default="")
    tags = models.ManyToManyField("EventTag", related_name="archived_events")

    class Meta:
        ordering = ["-last_alert_time"]

    @classmethod
    def archive_event(cls, event: Event) -> None:
        archive_event = cls(
            id=event.id,
            network_code=event.network_code,
            hostname=event.hostname,
            device_status=event.device_status,
            console=event.console,
            alert_source=event.alert_source,
            brief=event.brief,
            extra=event.extra,
            first_alert_time=event.first_alert_time,
            last_alert_time=event.last_alert_time,
            alerts=[event.alert_count],
            severity=event.severity,
            recovered=event.recovered,
            message=event.message,
            operation_status=event.operation_status,
            flow_result_status=event.flow_result_status,
            last_operator=event.last_operator,
            operation_history=event.operation_history,
            note=event.note,
            ack_time_cost=event.ack_time_cost,
            respond_time_cost=event.respond_time_cost,
            troubleshooting_time_cost=event.troubleshooting_time_cost,
            rcd_time_cost=event.rcd_time_cost,
            self_healing_time_cost=event.self_healing_time_cost,
            incident_ticket_no=event.incident_ticket_no,
        )
        tags = event.tags.only("id").all()
        alerts = Alert.objects.filter(event=event.id)
        notes = Note.objects.filter(event=event.id)

        with transaction.atomic():
            archive_event.save()
            archive_event.tags.set(tags)
            for alter in alerts:
                ArchivedAlert.objects.create(time=alter.time, message=alter.message, event=archive_event)
            for note in notes:
                ArchivedNote.objects.create(
                    content=note.content,
                    created_at=note.created_at,
                    user=note.user,
                    event=archive_event,
                    is_root_cause=note.is_root_cause,
                    root_cause_type=note.root_cause_type,
                    cr_number=note.cr_number,
                    cr_coordinator=note.cr_coordinator,
                )
            alerts.delete()
            notes.delete()
            event.delete()

    @property
    def alert_count(self) -> int:
        if isinstance(self.alerts[-1], int):  # pylint: disable=unsubscriptable-object
            return self.alerts[-1]  # pylint: disable=unsubscriptable-object
        return len(self.alerts)


class EventTag(models.Model):
    name = models.CharField(max_length=32, unique=True)
    description = models.CharField(max_length=512, default="")

    @classmethod
    def filter_by_name_or_create(cls, names: list[str]) -> QuerySet[EventTag] | list[EventTag]:
        if not names:
            return []
        tags = cls.objects.filter(name__in=names)
        existing_tag_names = [tag.name for tag in tags]
        if non_existing_tag_names := set(names) - set(existing_tag_names):
            # create tag if not exist
            for tag_name in non_existing_tag_names:
                EventTag.objects.create(name=tag_name, description=tag_name)
            tags = EventTag.objects.filter(name__in=names)
        return tags


class AlertMuteRule(models.Model):
    host_name = models.CharField(max_length=32)
    brief = models.CharField(max_length=256, verbose_name="alert type")
    message = models.TextField()
    expire_datetime = models.DateTimeField(blank=True)
    is_active = models.BooleanField(default=True)
    creator = models.CharField(max_length=32, blank=True)

    @classmethod
    def is_alert_blocked(cls, alert: AlertType) -> bool:
        conditions = {
            "host_name": alert["device"].hostname,
            "brief": alert["brief"],
            "message": alert["message"],
            "is_active": True,
            "expire_datetime__gt": timezone.now(),
        }
        return cls.objects.filter(**conditions).exists()


class Alert(models.Model):
    time = models.DateTimeField()
    message = models.TextField()
    event = models.ForeignKey(
        to="Event", on_delete=models.DO_NOTHING, db_index=True, db_constraint=False, related_name="alert_to_event"
    )

    @classmethod
    def create_new_alert(cls, alert: AlertType, event: Event) -> Alert:
        return cls.objects.create(time=alert["time"].isoformat(), message=alert["message"], event_id=event.id)


class ArchivedAlert(models.Model):
    time = models.DateTimeField()
    message = models.TextField()
    event = models.ForeignKey(
        to="ArchivedEvent",
        on_delete=models.DO_NOTHING,
        db_index=True,
        db_constraint=False,
        related_name="alert_to_archived",
    )


class Note(models.Model):
    (INCIDENT, MAINTAIN) = get_args(CRType)
    cr_type_choices = [
        (INCIDENT, "Incident"),
        (MAINTAIN, "Forgot to set maintain"),
    ]
    is_root_cause = models.BooleanField(default=False)
    root_cause_type = models.CharField(max_length=22, choices=cr_type_choices, null=True)
    cr_number = models.CharField(max_length=20, null=True)
    cr_coordinator = models.CharField(max_length=64, null=True)
    content = models.TextField(default="")
    created_at = models.DateTimeField(auto_now_add=True)
    user = models.CharField(max_length=32, null=True)
    event = models.ForeignKey(
        to="Event",
        on_delete=models.DO_NOTHING,
        db_index=True,
        db_constraint=False,
        related_name="notes",
    )


class ArchivedNote(models.Model):
    is_root_cause = models.BooleanField(default=False)
    root_cause_type = models.CharField(max_length=22, null=True)
    cr_number = models.CharField(max_length=20, null=True)
    cr_coordinator = models.CharField(max_length=64, null=True)
    content = models.TextField(default="")
    created_at = models.DateTimeField()
    user = models.CharField(max_length=32, null=True)
    event = models.ForeignKey(
        to="ArchivedEvent",
        on_delete=models.DO_NOTHING,
        db_index=True,
        db_constraint=False,
        related_name="archived_notes",
    )


class ExtendEventInfo(models.Model):
    related_interfaces = models.TextField(default="")
    created_at = models.DateTimeField(auto_now_add=True)
    event = models.OneToOneField(to=Event, on_delete=models.CASCADE)

    @classmethod
    def create_new_extendeventinfo(cls, alert: AlertType, event: Event) -> None:
        cls.objects.create(related_interfaces=alert["related_interfaces"], event_id=event.id)

    @classmethod
    def update_extendeventinfo(cls, alert: AlertType, event: Event) -> None:
        cls.objects.filter(event_id=event.id).update(related_interfaces=alert["related_interfaces"])


class MaintenanceNotice(models.Model):
    created_at = models.DateTimeField(auto_now_add=True)
    display_start = models.DateTimeField()
    display_end = models.DateTimeField()
    notice_summary = models.TextField()
    notice_detail = JSONField(default=list)

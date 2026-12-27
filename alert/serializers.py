import copy
import datetime
import json
import logging
from typing import Callable, TypedDict

from django.conf import settings
from django.db.models.query_utils import DeferredAttribute
from django.utils import timezone
from django_redis import get_redis_connection
from drf_extension.common.const import THIRD_PARTY_ERROR
from drf_extension.serializer_error_handler import ValidatorMixin
from requests import HTTPError
from requests.exceptions import Timeout
from rest_framework import serializers
from rest_framework.exceptions import ValidationError
from rest_framework.serializers import raise_errors_on_nested_writes
from rest_framework.utils import model_meta

from utils.ldap_api import LDAPHandler
from utils.snow import SNowHandler
from utils.structure import GeneralReturnData, T

from .models import (
    Alert,
    AlertMuteRule,
    ArchivedAlert,
    ArchivedEvent,
    ArchivedNote,
    Event,
    EventTag,
    FlowResultStatus,
    MaintenanceNotice,
    Note,
    OperationStatus,
)
from .tasks import atom_send_email
from .utils.api import fetch_device

logger = logging.getLogger(__name__)


class DeviceBrief(TypedDict):
    name: str
    dev_class: str
    model: str


class EventTagSerializer(serializers.ModelSerializer[EventTag]):
    class Meta:
        model = EventTag
        fields = "__all__"


class ArchivedEventSerializer(serializers.ModelSerializer[ArchivedEvent]):
    alert_count = serializers.SerializerMethodField()
    latest_note = serializers.SerializerMethodField()
    note_count = serializers.SerializerMethodField()
    is_root_cause = serializers.SerializerMethodField()

    class Meta:
        model = ArchivedEvent
        exclude = ["tags", "alerts", "note"]

    def get_alert_count(self, obj: ArchivedEvent) -> int:
        return obj.alert_count

    def get_latest_note(self, obj: ArchivedEvent) -> str:
        if not obj.archived_notes.all():
            return ""
        latest_created_at = max(note.created_at for note in obj.archived_notes.all())
        for note in obj.archived_notes.all():
            if latest_created_at == note.created_at:
                return note.content
        return ""

    def get_note_count(self, obj: ArchivedEvent) -> int:
        note_count = 0
        for _ in obj.archived_notes.all():
            note_count += 1
        return note_count

    def get_is_root_cause(self, obj: ArchivedEvent) -> bool:
        if not obj.archived_notes.all():
            return False
        for note in obj.archived_notes.all():
            if note.is_root_cause:
                return True
        return False


class ArchivedAlertSerializer(serializers.ModelSerializer[ArchivedAlert]):
    class Meta:
        model = ArchivedAlert
        exclude = ["id", "event"]


class ArchivedNoteSerializer(serializers.ModelSerializer[ArchivedNote]):
    class Meta:
        model = ArchivedNote
        fields = "__all__"


class EventSerializer(serializers.ModelSerializer[Event]):
    alert_count = serializers.SerializerMethodField()
    latest_note = serializers.SerializerMethodField()
    note_count = serializers.SerializerMethodField()
    is_root_cause = serializers.SerializerMethodField()
    related_interfaces = serializers.SerializerMethodField()

    class Meta:
        model = Event
        exclude = ["tags", "alerts", "note"]
        read_only_fields = [
            field.name
            for field in Event._meta.fields
            if field.name
            not in [
                "note",
                "operation_status",
                "flow_result_status",
                "incident_ticket_no",
                "incident_ticket_t_id",
                "severity",
            ]
        ]

    def get_alert_count(self, obj: Event) -> int:
        return obj.alert_count

    def get_latest_note(self, obj: Event) -> str:
        if not obj.notes.all():
            return ""
        latest_created_at = max(note.created_at for note in obj.notes.all())
        for note in obj.notes.all():
            if latest_created_at == note.created_at:
                return note.content
        return ""

    def get_note_count(self, obj: Event) -> int:
        note_count = 0
        for _ in obj.notes.all():
            note_count += 1
        return note_count

    def get_is_root_cause(self, obj: Event) -> bool:
        if not obj.notes.all():
            return False
        for note in obj.notes.all():
            if note.is_root_cause:
                return True
        return False

    def get_related_interfaces(self, obj: Event) -> str:
        if hasattr(obj, "extendeventinfo"):
            return obj.extendeventinfo.related_interfaces
        return ""

    def validate_operation_status(self, value: OperationStatus) -> OperationStatus:
        assert isinstance(Event.operation_status, DeferredAttribute)
        assert isinstance(Event.flow_result_status, DeferredAttribute)
        self._validate_update_together(
            Event.operation_status.field_name,  # pylint: disable=no-member
            Event.flow_result_status.field_name,  # pylint: disable=no-member
        )
        assert isinstance(self.instance, Event)
        if not self.instance.operation_is_allowed(value):
            raise serializers.ValidationError(
                f"wrong operation_status change: {self.instance.operation_status} --> {value}"
            )
        return value

    def validate_flow_result_status(self, value: FlowResultStatus) -> FlowResultStatus:
        assert isinstance(Event.operation_status, DeferredAttribute)
        assert isinstance(Event.flow_result_status, DeferredAttribute)
        self._validate_update_together(
            Event.flow_result_status.field_name,  # pylint: disable=no-member
            Event.operation_status.field_name,  # pylint: disable=no-member
        )
        assert isinstance(self.instance, Event)
        if not self.instance.flow_result_status_is_allowed(value):
            raise serializers.ValidationError(
                f"wrong flow_result_status change: {self.instance.flow_result_status} --> {value}"
            )
        return value

    def validate_incident_ticket_t_id(self, value: str) -> str:
        if self.context["request"]._request.method == "PATCH":  # pylint: disable=protected-access
            if SNowHandler.is_incident_ticket_tid_validate(value):
                return value
            raise serializers.ValidationError(f"{value} is invalidated: No incident ticket match in SNow")
        return value

    def _validate_update_together(self, current_field: str, invalidate_field: str) -> None:
        """judge if the invalidate field exists in request
        when you change current field"""
        if self.context["request"]._request.method == "PATCH":  # pylint: disable=protected-access
            if invalidate_field in self.context["request"].data.keys():
                raise serializers.ValidationError(f"{current_field} and {invalidate_field} can't update together!")

    @property
    def probe_trigger_mapping(self) -> dict[str, Callable[[GeneralReturnData], None]]:
        assert isinstance(Event.operation_status, DeferredAttribute)
        assert isinstance(Event.flow_result_status, DeferredAttribute)
        trigger_mapping: dict[str, Callable[[GeneralReturnData], None]] = {
            Event.operation_status.field_name: self._on_operation_status,  # pylint: disable=no-member
            Event.flow_result_status.field_name: self._on_flow_result_status,  # pylint: disable=no-member
        }
        return trigger_mapping

    def to_internal_value(self, data: T) -> T:
        ret = super().to_internal_value(data)
        new_ret = copy.deepcopy(ret)
        for probe_key, trigger_method in self.probe_trigger_mapping.items():
            if probe_key in ret:
                trigger_method(new_ret)
        return new_ret

    def _on_operation_status(self, ret: GeneralReturnData) -> None:
        username = self.context["request"].headers["User"]
        assert isinstance(self.instance, Event)
        assert isinstance(Event.operation_status, DeferredAttribute)
        info = self.instance.get_new_operation_info(
            username, ret[Event.operation_status.field_name]  # pylint: disable=no-member
        )
        ret.update(info)
        time_cost = self.instance.get_time_cost_info(
            ret[Event.operation_status.field_name]  # pylint: disable=no-member
        )
        ret.update(time_cost)

    def _on_flow_result_status(self, ret: GeneralReturnData) -> None:
        assert isinstance(Event.flow_result_status, DeferredAttribute)
        assert isinstance(Event.operation_status, DeferredAttribute)
        assert isinstance(Event.incident_ticket_t_id, DeferredAttribute)
        if ret[Event.flow_result_status.field_name] in Event.ABNORMAL_STATES:  # pylint: disable=no-member
            ret.update(
                {
                    Event.operation_status.field_name: Event.UNACK,  # pylint: disable=no-member
                    Event.incident_ticket_t_id.field_name: "",  # pylint: disable=no-member
                }
            )
        elif ret[Event.flow_result_status.field_name] == Event.DONE:  # pylint: disable=no-member
            ret.update({Event.operation_status.field_name: Event.RESOLVED})  # pylint: disable=no-member
        else:
            return
        self._on_operation_status(ret)

    def update(self, instance: Event, validated_data: GeneralReturnData) -> Event:
        raise_errors_on_nested_writes("update", self, validated_data)
        info = model_meta.get_field_info(instance)

        m2m_fields = []
        update_fields = []
        for attr, value in validated_data.items():
            if attr in info.relations and info.relations[attr].to_many:
                m2m_fields.append((attr, value))
            else:
                setattr(instance, attr, value)
                update_fields.append(attr)

        instance.save(update_fields=update_fields)

        for attr, value in m2m_fields:
            field = getattr(instance, attr)
            field.set(value)

        return instance


class AlertSerializer(serializers.ModelSerializer[Alert]):
    class Meta:
        model = Alert
        exclude = ["id", "event"]


class NoteSerializer(serializers.ModelSerializer[Note]):
    class Meta:
        model = Note
        fields = "__all__"
        extra_kwargs = {"root_cause_type": {"required": False}}

    def validate(self, attrs: GeneralReturnData) -> GeneralReturnData:
        root_cause_type = attrs.get("root_cause_type", None)
        if Note.MAINTAIN == root_cause_type:
            # get cr coordinator, verify coordinator through ldap, send email to coordinator
            cr_number = attrs["cr_number"]
            coordinator = attrs["cr_coordinator"]
            event = attrs["event"]
            with LDAPHandler() as client:
                if not client.verify_user(coordinator):
                    raise ValidationError(f"Current user:{coordinator} does not exist, please confirm")
            # send email
            atom_send_email.apply_async(
                kwargs={
                    "cr_number": cr_number,
                    "event_list": [event.email_event_to_dict()],
                    "coordinator": coordinator,
                }
            )
        return attrs


class BulkCreationNoteSerializer(serializers.ModelSerializer[Note]):
    event_ids = serializers.ListField(child=serializers.IntegerField(), write_only=True)

    class Meta:
        model = Note
        exclude = ["id", "event"]
        extra_kwargs = {"root_cause_type": {"required": False}}

    def validate(self, attrs: GeneralReturnData) -> GeneralReturnData:
        root_cause_type = attrs.get("root_cause_type", None)
        if Note.MAINTAIN == root_cause_type:
            # get cr coordinator, verify coordinator through ldap, send email to coordinator
            cr_number = attrs["cr_number"]
            coordinator = attrs["cr_coordinator"]
            # event_list = [Event.objects.filter(pk=eid).first() for eid in attr["event_ids"]]
            event_list = []
            for eid in attrs["event_ids"]:
                event = Event.objects.filter(pk=eid).first()
                assert event is not None
                event_list.append(event.email_event_to_dict())

            with LDAPHandler() as client:
                if not client.verify_user(coordinator):
                    raise ValidationError(f"Current user:{coordinator} does not exist, please confirm")
            # send email
            atom_send_email.apply_async(
                kwargs={
                    "cr_number": cr_number,
                    "event_list": event_list,
                    "coordinator": coordinator,
                }
            )
        return attrs

    def create(self, validated_data: GeneralReturnData) -> Note:
        event_ids = validated_data.pop("event_ids")
        validated_data.update({"user": self.context["request"].headers["User"]})
        bulk_creation_notes = []
        note_obj = None
        for eid in event_ids:
            note_obj = Note(**validated_data, event_id=eid)
            bulk_creation_notes.append(note_obj)
        Note.objects.bulk_create(bulk_creation_notes, batch_size=10)
        assert note_obj is not None
        return note_obj


class EventDispatchSerializer(serializers.ModelSerializer[Event]):
    device_info = serializers.SerializerMethodField()

    def get_device_info(self, obj: Event) -> DeviceBrief:
        device = fetch_device(hostname=obj.hostname)
        assert device is not None
        return {"name": device.hostname, "dev_class": device.type, "model": device.model}

    class Meta:
        model = Event
        fields = "__all__"


class IncidentTicketCreateSerializer(ValidatorMixin, serializers.Serializer[GeneralReturnData]):
    event_id = serializers.IntegerField()
    redis = get_redis_connection()

    def to_internal_value(self, data: GeneralReturnData) -> GeneralReturnData:
        if "event_id" in data and Event.objects.get(id=data["event_id"]).incident_ticket_t_id:
            raise ValidationError(detail={"incident_ticket_transaction_id": "incident ticket already exist!"})
        ret = super().to_internal_value(data)

        event = Event.objects.filter(id=ret["event_id"]).first()
        assert event is not None
        incident_ticket_t_id = self._get_incident_ticket_t_id(event, data["user_name"])
        create_ticket_time = datetime.datetime.now().timestamp()
        event_data = {str(event.id): create_ticket_time}
        self.redis.hset(settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO, incident_ticket_t_id, json.dumps(event_data))
        assert isinstance(Event.incident_ticket_t_id, DeferredAttribute)
        ret[Event.incident_ticket_t_id.field_name] = incident_ticket_t_id  # pylint: disable=no-member
        return ret

    def _get_incident_ticket_t_id(self, event: Event, user_name: str) -> str:
        try:
            incident_ticket_t_id = SNowHandler.create_incident_and_assign_ticket(user_name, event)
            return incident_ticket_t_id
        except (HTTPError, Timeout) as exc:
            logger.error(f"create incident ticket " f"failed! Details:{exc}")
            raise ValidationError(
                {
                    "error": THIRD_PARTY_ERROR,
                    "detail": {
                        "fields": ["incident_ticket_t_id"],
                        "message": [f"create incident ticket failed! Details:{exc}"],
                    },
                }
            ) from exc
        except Exception:
            import traceback

            logger.error(traceback.format_exc())
            raise ValidationError(
                {
                    "error": THIRD_PARTY_ERROR,
                    "detail": {"fields": ["incident_ticket_t_id"], "message": ["create incident ticket failed!"]},
                }
            )


class IncidentTicketUpdateSerializer(ValidatorMixin, serializers.Serializer[GeneralReturnData]):
    event_id = serializers.IntegerField()
    incident_ticket_no = serializers.CharField(allow_blank=True)
    incident_ticket_t_id = serializers.CharField(allow_blank=True)


class AlertMuteRuleSerializer(serializers.ModelSerializer[AlertMuteRule]):
    class Meta:
        model = AlertMuteRule
        exclude = ("is_active",)

    def create(self, validated_data: GeneralReturnData) -> AlertMuteRule:
        validated_data["expire_datetime"] = timezone.now() + datetime.timedelta(hours=24)
        validated_data["creator"] = self.context["request"].headers["User"]
        return super().create(validated_data)


class EventNotificationSerializer(serializers.ModelSerializer[Event]):
    device_info = serializers.SerializerMethodField(read_only=True)
    tags = EventTagSerializer(many=True, read_only=True)

    def get_device_info(self, obj: Event) -> DeviceBrief:
        device = fetch_device(hostname=obj.hostname)
        assert device is not None
        return {"name": device.hostname, "dev_class": device.type, "model": device.model}

    class Meta:
        model = Event
        fields = ["brief", "device_info", "id", "message", "tags"]
        read_only_fields = ["brief", "device_info", "id", "message", "tags"]


class MaintenanceNoticeSerializer(serializers.ModelSerializer[MaintenanceNotice]):
    class Meta:
        model = MaintenanceNotice
        fields = "__all__"

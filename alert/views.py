from __future__ import annotations

import logging
import time
from typing import Any

import redis
from django.db.models.query import QuerySet
from django.utils.decorators import method_decorator
from django_redis import get_redis_connection
from drf_extension.cache_tool import cache_page, clean_cached_page
from drf_spectacular.utils import extend_schema, inline_serializer
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action, api_view
from rest_framework.fields import IntegerField
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.serializers import BaseSerializer
from rest_framework.viewsets import GenericViewSet

from . import filters, serializers
from .models import (
    Alert,
    AlertMuteRule,
    ArchivedAlert,
    ArchivedEvent,
    ArchivedNote,
    Event,
    EventTag,
    MaintenanceNotice,
    Note,
)
from .serializers import (
    EventSerializer,
    IncidentTicketCreateSerializer,
    IncidentTicketUpdateSerializer,
)
from .utils.const import UNREAD_EVENT_KEY

logger = logging.getLogger(__name__)

EventID = inline_serializer("EventID", {"id": IntegerField()})


@method_decorator(cache_page(10, key_prefix="Event"), name="list")
@method_decorator(clean_cached_page(key_prefix="Event"), name="update")
@method_decorator(clean_cached_page(key_prefix="Event"), name="create_incident_ticket")
class EventViewSet(mixins.UpdateModelMixin, mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Event.objects.prefetch_related("notes", "extendeventinfo")
    serializer_class = serializers.EventSerializer
    filterset_class = filters.EventFilter
    ordering_fields = "__all__"

    @extend_schema(request=IncidentTicketCreateSerializer, responses={status.HTTP_200_OK: EventSerializer})
    @action(detail=False, methods=["post"], url_path="incident_ticket")
    def create_incident_ticket(self, request: Request) -> Response:
        login_id = request.META.get("HTTP_USER")
        last_name = request.META.get("HTTP_LASTNAME")
        first_name = request.META.get("HTTP_FIRSTNAME")

        serializer = IncidentTicketCreateSerializer(
            data={"login_id": login_id, "user_name": f"{first_name} {last_name}", **request.data}
        )
        if serializer.is_valid():
            event = Event.objects.filter(id=serializer.validated_data["event_id"]).first()
            assert event is not None
            event.set_incident_ticket_t_id(serializer.validated_data["incident_ticket_t_id"])
            event_data = EventSerializer(event).data
            return Response(event_data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)

    @extend_schema(request=IncidentTicketUpdateSerializer, responses={status.HTTP_200_OK: EventSerializer})
    @action(detail=False, methods=["patch"], url_path="update_ticket_number_tid")
    def update_ticket_number_tid(self, request: Request) -> Response:
        serializer = IncidentTicketUpdateSerializer(data=request.data)
        if serializer.is_valid():
            event = Event.objects.filter(id=serializer.validated_data["event_id"]).first()
            assert event is not None
            event.set_incident_ticket_no(serializer.validated_data["incident_ticket_no"])
            event.set_incident_ticket_t_id(serializer.validated_data["incident_ticket_t_id"])
            event_data = EventSerializer(event).data
            return Response(event_data)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@method_decorator(cache_page(10, key_prefix="Alert"), name="list")
class AlertViewSet(mixins.ListModelMixin, GenericViewSet):
    queryset = Alert.objects.all()
    serializer_class = serializers.AlertSerializer

    def get_queryset(self) -> QuerySet[Alert]:
        return Alert.objects.filter(event_id=self.kwargs["event_pk"]).order_by("-time")


@method_decorator(cache_page(10, key_prefix="Note"), name="list")
@method_decorator(clean_cached_page(key_prefix="Note"), name="create")
@method_decorator(clean_cached_page(key_prefix="Event"), name="create")
@method_decorator(clean_cached_page(key_prefix="Note"), name="update")
@method_decorator(clean_cached_page(key_prefix="Note"), name="destroy")
class NoteViewSet(  # pylint: disable=too-many-ancestors
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Note.objects.all()
    serializer_class = serializers.NoteSerializer

    def get_queryset(self) -> QuerySet[Note]:
        return Note.objects.filter(event_id=self.kwargs["event_pk"]).order_by("-created_at")

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        request.data.update({"event": self.kwargs["event_pk"]})
        request.data.update({"user": request.META.get("HTTP_USER")})
        return super().create(request, *args, **kwargs)

    def update(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        instance = self.get_object()
        user = request.META.get("HTTP_USER")
        if not user == instance.user:
            return Response(
                status=status.HTTP_403_FORBIDDEN,
                data=f"The current user: {user} does not have any permission to operate the note",
            )
        return super().update(request, *args, **kwargs)

    def destroy(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        instance = self.get_object()
        user = request.META.get("HTTP_USER")
        if not user == instance.user:
            return Response(
                status=status.HTTP_403_FORBIDDEN,
                data=f"The current user: {user} does not have any permission to operate the note",
            )
        return super().destroy(request, *args, **kwargs)


@method_decorator(clean_cached_page(key_prefix="BulkCreationNote"), name="create")
@method_decorator(clean_cached_page(key_prefix="Event"), name="create")
class BulkCreationNoteViewSet(  # pylint: disable=too-many-ancestors
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Note.objects.all()
    serializer_class = serializers.BulkCreationNoteSerializer


@method_decorator(cache_page(10, key_prefix="Note"), name="list")
@method_decorator(clean_cached_page(key_prefix="Note"), name="create")
@method_decorator(clean_cached_page(key_prefix="Event"), name="create")
@method_decorator(clean_cached_page(key_prefix="Note"), name="update")
@method_decorator(clean_cached_page(key_prefix="Note"), name="destroy")
class AnyNoteViewSet(  # pylint: disable=too-many-ancestors
    mixins.ListModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Note.objects.all()
    serializer_class = serializers.NoteSerializer  # The logic here is the same as note, so use the same serializers

    def get_queryset(self) -> QuerySet[Note]:
        return Note.objects.filter(event_id=self.kwargs["event_pk"]).order_by("-created_at")

    def create(self, request: Request, *args: Any, **kwargs: Any) -> Response:
        request.data.update({"event": self.kwargs["event_pk"]})
        request.data.update({"user": request.META.get("HTTP_USER")})
        return super().create(request, *args, **kwargs)


@method_decorator(clean_cached_page(key_prefix="BulkCreationNote"), name="create")
@method_decorator(clean_cached_page(key_prefix="Event"), name="create")
class BulkCreationAnyNoteViewSet(  # pylint: disable=too-many-ancestors
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Note.objects.all()
    serializer_class = (
        serializers.BulkCreationNoteSerializer
    )  # The logic here is the same as bulk_creation_note, so use the same serializers


@method_decorator(cache_page(10, key_prefix="ArchivedEvent"), name="list")
class ArchivedEventViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = ArchivedEvent.objects.prefetch_related("archived_notes")
    serializer_class = serializers.ArchivedEventSerializer
    filterset_class = filters.ArchivedEventFilter
    ordering_fields = "__all__"


@method_decorator(cache_page(10, key_prefix="ArchivedAlert"), name="list")
class ArchivedAlertViewSet(mixins.ListModelMixin, GenericViewSet):
    queryset = ArchivedAlert.objects.all()
    serializer_class = serializers.ArchivedAlertSerializer

    def get_queryset(self) -> QuerySet[ArchivedAlert]:
        return ArchivedAlert.objects.filter(event_id=self.kwargs["archived_event_pk"]).order_by("-time")


@method_decorator(cache_page(10, key_prefix="ArchivedNote"), name="list")
class ArchivedNoteViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = ArchivedNote.objects.all()
    serializer_class = serializers.ArchivedNoteSerializer

    def get_queryset(self) -> QuerySet[ArchivedNote]:
        return ArchivedNote.objects.filter(event_id=self.kwargs["archived_event_pk"]).order_by("-created_at")


class EventTagViewSet(viewsets.ModelViewSet):  # pylint: disable=too-many-ancestors
    queryset = EventTag.objects.all()
    serializer_class = serializers.EventTagSerializer


@method_decorator(cache_page(10, key_prefix="AlertMuteRule"), name="list")
@method_decorator(clean_cached_page(key_prefix="AlertMuteRule"), name="create")
@method_decorator(clean_cached_page(key_prefix="AlertMuteRule"), name="destroy")
class AlertMuteRuleViewSet(  # pylint: disable=too-many-ancestors
    mixins.ListModelMixin, mixins.CreateModelMixin, mixins.DestroyModelMixin, GenericViewSet
):
    queryset = AlertMuteRule.objects.all()
    serializer_class = serializers.AlertMuteRuleSerializer

    def get_serializer(self, *args: Any, **kwargs: Any) -> BaseSerializer[Any]:
        """if an array is passed, set serializer to many"""
        kwargs["many"] = True
        assert self.serializer_class is not None
        return super().get_serializer(*args, **kwargs)


@method_decorator(cache_page(10, key_prefix="MaintenanceNotice"), name="list")
@method_decorator(clean_cached_page(key_prefix="MaintenanceNotice"), name="create")
@method_decorator(clean_cached_page(key_prefix="MaintenanceNotice"), name="update")
class MaintenanceNoticeViewSet(mixins.ListModelMixin, mixins.CreateModelMixin, mixins.UpdateModelMixin, GenericViewSet):
    queryset = MaintenanceNotice.objects.all()
    serializer_class = serializers.MaintenanceNoticeSerializer


@extend_schema(description="Get unread event id list")
@api_view(["GET"])
def unread(_: Request) -> Response:
    redis_client: redis.client.Redis = get_redis_connection()  # type: ignore
    e_ids = list(redis_client.zrange(UNREAD_EVENT_KEY, 0, 1 << 32))
    if e_ids and hasattr(e_ids[0], "decode"):
        e_ids = [i.decode() for i in e_ids]
    resp = [int(e_id) for e_id in e_ids]
    return Response(data={"events": resp})


@extend_schema(description="set event as read", request=EventID)
@api_view(["POST"])
def read(request: Request) -> Response:
    redis_client: redis.client.Redis = get_redis_connection()  # type: ignore
    event_id = request.data["id"]
    redis_client.zrem(UNREAD_EVENT_KEY, str(event_id))
    return Response(data={"id": event_id})


@extend_schema(description="set event as unread", request=EventID)
@api_view(["POST"])
def mark_as_unread(request: Request) -> Response:
    redis_client: redis.client.Redis = get_redis_connection()  # type: ignore
    event_id = request.data["id"]
    redis_client.zadd(UNREAD_EVENT_KEY, {str(event_id): int(time.time())})
    return Response(data={"id": event_id})

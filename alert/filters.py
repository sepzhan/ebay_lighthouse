from __future__ import annotations

from django.db.models.query import QuerySet
from django_filters import CharFilter
from django_filters import rest_framework as filters

from .models import ArchivedEvent, Event


class EventFilter(filters.FilterSet):
    notes__content__contains = CharFilter(method="note_filter_method")
    notes__content__icontains = CharFilter(method="note_filter_method")
    extendeventinfo__related_interfaces__icontains = CharFilter(method="related_interfaces_filter_method")

    def note_filter_method(self, queryset: QuerySet[Event], name: str, value: str) -> QuerySet[Event]:
        if isinstance(name, str) and name.endswith("icontains"):
            return queryset.filter(notes__content__icontains=value).distinct()
        return queryset.filter(notes__content__contains=value).distinct()

    def related_interfaces_filter_method(self, queryset: QuerySet[Event], name: str, value: str) -> QuerySet[Event]:
        return queryset.filter(extendeventinfo__related_interfaces__icontains=value).distinct()

    class Meta:
        model = Event
        fields = {
            "id": ["exact", "in"],
            "network_code": ["exact", "in"],
            "hostname": ["exact", "in", "contains", "icontains"],
            "device_status": ["exact", "in"],
            "console": ["exact", "in"],
            "alert_source": ["exact", "in"],
            "brief": ["exact", "contains", "icontains"],
            "first_alert_time": ["gte", "lte"],
            "last_alert_time": ["gte", "lte"],
            "severity": ["exact", "in"],
            "recovered": ["exact", "in"],
            "message": ["contains", "icontains", "exact"],
            "operation_status": ["exact", "in"],
            "flow_result_status": ["exact", "in"],
            "last_operator": ["exact", "in"],
            "ack_time_cost": ["gte", "lte"],
            "respond_time_cost": ["gte", "lte"],
            "troubleshooting_time_cost": ["gte", "lte"],
            "rcd_time_cost": ["gte", "lte"],
            "incident_ticket_no": ["contains", "icontains", "exact"],
            "tags__id": ["exact", "in"],
        }


class ArchivedEventFilter(filters.FilterSet):
    notes__content__contains = CharFilter(
        field_name="archived_notes__content", lookup_expr="contains", method="note_filter_method"
    )
    notes__content__icontains = CharFilter(
        field_name="archived_notes__content", lookup_expr="icontains", method="note_filter_method"
    )

    def note_filter_method(self, queryset: QuerySet[ArchivedEvent], name: str, value: str) -> QuerySet[ArchivedEvent]:
        if isinstance(name, str) and name.endswith("icontains"):
            return queryset.filter(archived_notes__content__icontains=value).distinct()
        return queryset.filter(archived_notes__content__contains=value).distinct()

    class Meta:
        model = ArchivedEvent
        fields = {
            "id": ["exact", "in"],
            "network_code": ["exact", "in"],
            "hostname": ["exact", "in", "contains", "icontains"],
            "device_status": ["exact", "in"],
            "console": ["exact", "in"],
            "alert_source": ["exact", "in"],
            "brief": ["exact", "contains", "icontains"],
            "first_alert_time": ["gte", "lte"],
            "last_alert_time": ["gte", "lte"],
            "severity": ["exact", "in"],
            "recovered": ["exact", "in"],
            "message": ["contains", "icontains", "exact"],
            "operation_status": ["exact", "in"],
            "flow_result_status": ["exact", "in"],
            "last_operator": ["exact", "in"],
            "ack_time_cost": ["gte", "lte"],
            "respond_time_cost": ["gte", "lte"],
            "troubleshooting_time_cost": ["gte", "lte"],
            "rcd_time_cost": ["gte", "lte"],
            "incident_ticket_no": ["contains", "icontains", "exact"],
            "tags__id": ["exact", "in"],
        }

from typing import TypeVar, no_type_check

from django.db.models import F
from drf_extension.view_mixins import (
    BulkUpdateMixin,
    DeleteModelMixin,
    ListChoicesMixin,
    ListDistinctMixinDeprecate,
)
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from gns_api.exception import CrNumberIsNotCorrect
from requests import HTTPError
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.fields import CharField, DateTimeField, IntegerField
from rest_framework.request import Request
from rest_framework.response import Response

from utils.exception import CrNumberHaveNotDateError
from utils.snow import SNowHandler

from . import filters, serializers
from .models import (
    Device,
    DeviceOperationHistory,
    DeviceTag,
    Location,
    LocationTag,
    Model,
    Module,
)

_MT_co = TypeVar("_MT_co", bound=Model, covariant=True)


class LocationTagViewSet(viewsets.ModelViewSet):  # pylint: disable=too-many-ancestors
    queryset = LocationTag.objects.all()
    serializer_class = serializers.LocationTagSerializer
    filterset_class = filters.LocationTagFilter
    ordering_fields: list[str] = []


class LocationViewSet(ListChoicesMixin, viewsets.ModelViewSet):  # pylint: disable=too-many-ancestors
    queryset = Location.objects.all().prefetch_related("tags")
    serializer_class = serializers.LocationSerializer
    filterset_class = filters.LocationFilter
    ordering_fields = "__all__"
    choice_fields = "__all__"


class LocationShortcutViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Location.objects.all().only("id", "network_code")
    serializer_class = serializers.LocationShortcutSerializer
    pagination_class = None


class DeviceTagViewSet(viewsets.ModelViewSet):  # pylint: disable=too-many-ancestors
    queryset = DeviceTag.objects.all()
    serializer_class = serializers.DeviceTagSerializer
    filterset_class = filters.DeviceTagFilter
    ordering_fields: list[str] = []


class DeviceViewSet(  # pylint: disable=too-many-ancestors
    ListDistinctMixinDeprecate, ListChoicesMixin, viewsets.ModelViewSet, BulkUpdateMixin
):
    queryset = (
        Device.objects.all()
        .select_related("location", "device_model")
        .annotate(location__network_code=F("location__network_code"))
        .prefetch_related("tags")
    )
    serializer_class = serializers.DeviceSerializer
    filterset_class = filters.DeviceFilter
    ordering_fields = [f.name for f in Device._meta.fields] + [
        "location__network_code",
        "device_model__pid",
        "location__region",
    ]
    choice_fields = "__all__"
    distinct_fields = ["firmware_version"]
    lookup_field = "id"

    @no_type_check
    def get_serializer_class(self):
        if self.action == "retrieve":
            return serializers.DeviceRetrieveSerializer
        return super().get_serializer_class()

    @extend_schema(
        parameters=[
            OpenApiParameter(
                name="cr_number",
                type=OpenApiTypes.STR,
                required=True,
                description="cr_number for request SNow start_datetime and end_datetime",
            )
        ],
        responses={
            status.HTTP_200_OK: inline_serializer(
                "CRDatetime", {"cr_start_datetime": DateTimeField(), "cr_end_datetime": DateTimeField()}
            )
        },
    )
    @action(detail=False, methods=["get"], url_path="cr_datetime")
    def get_cr_datetime(self, request: Request) -> Response:
        cr_number = request.query_params["cr_number"]
        try:
            (cr_start_datetime, cr_end_datetime) = SNowHandler.get_start_and_end_datetime_by_cr(cr_number)
            return Response({"cr_start_datetime": cr_start_datetime, "cr_end_datetime": cr_end_datetime})
        except CrNumberIsNotCorrect:
            return Response(status=status.HTTP_400_BAD_REQUEST, data=f"CR number: {cr_number} is not exist in SNow!")
        except CrNumberHaveNotDateError:
            return Response(
                status=status.HTTP_200_OK,
                data={
                    "error": "No_cr_date",
                    "detail": f"Request failure! CR_number: {cr_number} have no CR schedule, "
                    f"Please enter the date manually.",
                },
            )
        except HTTPError as exc:
            return Response(
                status=status.HTTP_500_INTERNAL_SERVER_ERROR, data=f"get CR information failed! Details:{exc}"
            )

    @extend_schema(
        responses={
            status.HTTP_200_OK: inline_serializer("IDDeviceName", {"id": IntegerField(), "device_name": CharField()})
        }
    )
    @action(detail=False, methods=["get"], url_path="id_name_mapping")
    def get_id_name_mapping(self, request: Request) -> Response:
        queryset = self.filter_queryset(Device.objects.all()).values_list("id", "name")
        data = [{"id": obj[0], "device_name": obj[1]} for obj in queryset]
        return Response(data)


class ModelViewSet(  # pylint: disable=too-many-ancestors
    DeleteModelMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Model.objects.all()
    serializer_class = serializers.ModelSerializer
    filterset_class = filters.ModelFilter
    ordering_fields = "__all__"

    @extend_schema(
        responses={status.HTTP_200_OK: inline_serializer("IDModelName", {"id": IntegerField(), "pid": CharField()})}
    )
    @action(detail=False, methods=["get"], url_path="id_pid_mapping")
    def get_id_pid_mapping(self, request: Request) -> Response:
        queryset = self.filter_queryset(Model.objects.all()).values_list("id", "pid")
        data = [{"id": obj[0], "pid": obj[1]} for obj in queryset]
        return Response(data)


class ModuleViewSet(  # pylint: disable=too-many-ancestors
    ListChoicesMixin,
    mixins.CreateModelMixin,
    mixins.UpdateModelMixin,
    mixins.RetrieveModelMixin,
    mixins.ListModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Module.objects.all().select_related("device", "model")
    serializer_class = serializers.ModuleSerializer
    filterset_class = filters.ModuleFilter
    ordering_fields = [f.name for f in Module._meta.fields] + [
        "device__name",
        "model__pid",
        "model__eol",
        "model__eos",
        "model__eovs",
        "model__eosw",
    ]
    choice_fields = "__all__"

    @no_type_check
    def get_serializer_class(self):
        if self.action == "retrieve":
            return serializers.ModuleDetailSerializer
        if self.action in ["create", "partial_update"]:
            return serializers.ModuleCreateUpdateSerializer
        return super().get_serializer_class()


class LocationReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Location.objects.all().prefetch_related("tags")
    serializer_class = serializers.LocationReportSerializer
    filterset_class = filters.LocationFilter
    ordering_fields = "__all__"


class DeviceReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = (
        Device.objects.all()
        .select_related("location")
        .annotate(location__network_code=F("location__network_code"))
        .prefetch_related("tags")
    )
    serializer_class = serializers.DeviceReportSerializer
    filterset_class = filters.DeviceFilter
    ordering_fields = [f.name for f in Device._meta.fields] + [
        "location__network_code",
        "device_model__pid",
        "location__region",
    ]


class ModuleReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Module.objects.all().select_related("device", "model")
    serializer_class = serializers.ModuleReportSerializer
    filterset_class = filters.ModuleFilter
    ordering_fields = [f.name for f in Module._meta.fields] + [
        "device__name",
        "model__pid",
        "model__eol",
        "model__eos",
        "model__eovs",
        "model__eosw",
    ]


class ModelReportViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = Model.objects.all()
    serializer_class = serializers.ModelReportSerializer
    filterset_class = filters.ModelFilter
    ordering_fields = "__all__"


class DeviceOperationHistoryViewSet(mixins.ListModelMixin, mixins.RetrieveModelMixin, viewsets.GenericViewSet):
    queryset = DeviceOperationHistory.objects.all()
    serializer_class = serializers.DeviceOperationHistorySerializer
    filterset_class = filters.DeviceOperationHistoryFilter
    ordering_fields = "__all__"

from __future__ import annotations

import logging

from django.conf import settings
from django.db.models import Q, QuerySet
from django.utils.decorators import method_decorator
from drf_extension.cache_tool import cache_page
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer

# CR
from gns_api.exception import CrNumberIsNotCorrect
from requests import HTTPError
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ParseError
from rest_framework.fields import DateTimeField
from rest_framework.request import Request
from rest_framework.response import Response

from utils.exception import CrNumberHaveNotDateError
from utils.snow import SNowHandler

from . import filters, serializers
from .models import (
    ClearPassGroupNameToOwner,
    EndPointInfo,
    EndpointOwner,
    ExtraInterfaceMap,
    InterfaceBase,
)

logger = logging.getLogger(__name__)


@method_decorator(cache_page(10, key_prefix="Endpoint"), name="list")
class EndpointViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = EndPointInfo.objects.all()
    serializer_class = serializers.EndPointSerializer
    filterset_class = filters.EndPointFilter

    def _validate_mac_addr(self) -> None:
        mac_addr = self.request.query_params.get("mac_addr", None)
        if mac_addr:
            return
        mac_addrs = self.request.query_params.get("mac_addr__in", None)
        if not mac_addrs:
            raise ParseError(detail="mac_addr can not be empty")
        if len(mac_addrs.split(",")) > settings.MAC_LEN_LIMIT:
            raise ParseError(detail="This operation is risky and can a small number of inquiries")

    def _get_condition(self, init_iter: list[Q]) -> Q:
        condition = init_iter[0]
        for cond in init_iter[1:]:
            condition = condition | cond
        return condition

    def _get_nontrunk_qs(self, queryset: QuerySet[EndPointInfo]) -> QuerySet[EndPointInfo]:
        endpoint_list = queryset.filter().values_list("device_name", "interface_name")
        endpoint_iter = [Q(device_name=tup[0], name=tup[1]) for tup in endpoint_list]
        endpoint_condition = self._get_condition(endpoint_iter)
        trunk_list = InterfaceBase.objects.filter(Q(description__icontains="trunk"), endpoint_condition).values_list(
            "device_name", "name"
        )
        nontrunk_list = list(set(endpoint_list).difference(set(trunk_list)))
        if nontrunk_list:
            nontrunk_iter = [Q(device_name=tup[0], interface_name=tup[1]) for tup in nontrunk_list]
            nontrunk_condition = self._get_condition(nontrunk_iter)
            nontrunk_queryset = queryset.filter(nontrunk_condition).all()
            return nontrunk_queryset
        return self.queryset.none()

    def filter_queryset(self, queryset: QuerySet[EndPointInfo]) -> QuerySet[EndPointInfo]:
        self._validate_mac_addr()
        queryset = super().filter_queryset(queryset)
        is_not_trunk = self.request.query_params.get("is_not_trunk", None)
        if is_not_trunk and queryset:
            queryset = self._get_nontrunk_qs(queryset)
        return queryset


@method_decorator(cache_page(10, key_prefix="Interface"), name="list")
class InterfaceViewSet(mixins.ListModelMixin, mixins.UpdateModelMixin, viewsets.GenericViewSet):
    queryset = InterfaceBase.objects.all()
    serializer_class = serializers.InterfaceSerializer
    filterset_class = filters.InterfaceFilter
    ordering_fields = "__all__"

    @extend_schema(
        responses={
            status.HTTP_200_OK: inline_serializer(
                "CRDatetime", {"cr_start_time": DateTimeField(), "cr_end_time": DateTimeField()}
            )
        },
        parameters=[
            OpenApiParameter(
                name="cr_number",
                type=OpenApiTypes.STR,
                location=OpenApiParameter.QUERY,
                description="cr_number for request SNow start_datetime and end_datetime",
                required=True,
            )
        ],
    )
    @action(detail=False, methods=["get"], url_path="cr_datetime")
    def get_cr_datetime(self, request: Request) -> Response:
        cr_number = request.query_params["cr_number"]
        try:
            (_, cr_end_datetime) = SNowHandler.get_start_and_end_datetime_by_cr(cr_number)
            return Response({"cr_end_datetime": cr_end_datetime})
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


class ExtraInterfaceMapViewSet(viewsets.ModelViewSet):  # pylint: disable=too-many-ancestors
    queryset = ExtraInterfaceMap.objects.all()
    serializer_class = serializers.ExtraInterfaceMapSerializer
    filterset_class = filters.ExtraInterfaceMapFilter
    ordering_fields = "__all__"


@method_decorator(cache_page(10, key_prefix="EndpointOwner"), name="list")
class EndpointOwnerViewSet(mixins.ListModelMixin, viewsets.GenericViewSet):
    queryset = EndpointOwner.objects.all()
    serializer_class = serializers.EndpointOwnerSerializer
    filterset_class = filters.EndPointOwnerFilter
    ordering_fields = "__all__"


class ClearPassOwnerViewSet(viewsets.ModelViewSet):  # pylint: disable=too-many-ancestors
    queryset = ClearPassGroupNameToOwner.objects.all()
    serializer_class = serializers.ClearPassGroupNameToOwnerSerializer
    filterset_class = filters.ClearPassGroupNameToOwnerFilter
    ordering_fields = "__all__"

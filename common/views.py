from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema, inline_serializer
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.fields import BooleanField, CharField, JSONField, ListField
from rest_framework.request import Request
from rest_framework.response import Response

from lighthouse.celery import app
from utils.snow import SNowHandler


@extend_schema(
    description="check if incident ticket num is valid",
    parameters=[
        OpenApiParameter(
            name="incident_ticket_num",
            type=OpenApiTypes.STR,
            location=OpenApiParameter.PATH,
            description="incident ticket number",
            required=True,
        )
    ],
    responses={status.HTTP_200_OK: inline_serializer("IncidentValidation", {"is_validate": BooleanField()})},
)
@api_view(["GET"])
def check_incident_validation(_: Request, incident_ticket_num: str) -> Response:
    is_validate = SNowHandler.is_incident_ticket_num_validate(incident_ticket_num=incident_ticket_num)
    return Response({"is_validate": is_validate})


@extend_schema(
    description="check the coordinator of this cr number",
    parameters=[
        OpenApiParameter(
            name="cr_number",
            type=OpenApiTypes.STR,
            location=OpenApiParameter.PATH,
            description="change request number",
            required=True,
        )
    ],
    responses={status.HTTP_200_OK: inline_serializer("CRCoordinator", {"coordinator": CharField()})},
)
@api_view(["GET"])
def get_cr_coordinator(_: Request, cr_number: str) -> Response:
    coordinator = SNowHandler.get_cr_coordinator(cr_number=cr_number)
    return Response({"coordinator": coordinator})


@extend_schema(
    description="trigger celery task by task name",
    request=inline_serializer("CeleryTaskCall", {"task": CharField(), "args": ListField(), "kwargs": JSONField()}),
)
@api_view(["POST"])
def trigger_task(request: Request) -> Response:
    """**Danger!**
    Do not enable this view in Production"""
    task_name = request.data["task"]
    args = request.data.get("args")
    kwargs = request.data.get("kwargs")
    task = app.send_task(task_name, args=args, kwargs=kwargs)
    return Response({"task_id": task.id})

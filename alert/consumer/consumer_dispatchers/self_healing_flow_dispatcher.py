import json
import logging
import re
from datetime import datetime

import requests
from django.conf import settings
from django_redis import get_redis_connection
from drf_extension.auth import OauthClient
from requests import Response
from rest_framework import status

from utils.structure import DictStrAny

from ...models import Event
from .dispatcher import EventDispatcher

logger = logging.getLogger(__name__)


class FlowDispatcher(EventDispatcher):
    redis = get_redis_connection("default")

    def __init__(self) -> None:
        super().__init__(host=settings.LIGHTHOUSE_FLOW["host"], path=settings.LIGHTHOUSE_FLOW["path"]["flow-run"])

    def do_dispatch(self, data: DictStrAny, event: Event) -> None:
        logger.info(f"sending event to lighthouse-flow" f"event id: {event.id}")
        try:
            headers = {"Authorization": f"Bearer {OauthClient().get_access_token()}"}
            response = requests.post(
                url=self.url, json=data, headers=headers, verify=False, timeout=settings.COMMON_REQUESTS_TIMEOUT
            )
        except Exception:
            event.change_event_status(Event.UNACK)
            logger.warning(
                f"connect to lighthouse-flow error, will be unack in "
                f"lighthouse\n"
                f"request url: {self.url}\n"
                f"request body: {data}"
            )
            import traceback

            logger.error(traceback.format_exc())
        else:
            if response.status_code == status.HTTP_201_CREATED:
                self.on_created(event, response)
                return
            self.on_rejected(event, response, data)

    def on_created(self, event: Event, response: Response) -> None:
        event.change_event_status(Event.SELF_HEALING)
        # incident_ticket_no = json.loads(response.text)["incident_ticket_no"]
        # event.set_incident_ticket_no(incident_ticket_no)
        incident_ticket_t_id = json.loads(response.text)["incident_ticket_t_id"]
        create_ticket_time = datetime.now().timestamp()
        event_data = {str(event.id): create_ticket_time}
        self.redis.hset(settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO, incident_ticket_t_id, json.dumps(event_data))
        event.set_incident_ticket_t_id(incident_ticket_t_id)
        logger.info(f"event {event.id} be accepted by self-healing")

    def on_rejected(self, event: Event, response: Response, request_body: DictStrAny) -> None:
        event.change_event_status(Event.UNACK)
        if self._is_info_level(response):
            level = logger.info
        else:
            level = logger.warning
        level(
            f"event {event.id} be sent back by self-healing, will be "
            f"unack in lighthouse. Details as follow:\n"
            f"response status code is {response.status_code}\n"
            f"response body: {response.text}\n"
            f"request url: {self.url}\n"
            f"request body: {request_body}"
        )

    @staticmethod
    def _is_info_level(response: Response) -> bool:
        is_not_match_type = (
            response.status_code == status.HTTP_404_NOT_FOUND
            and re.search("can't match type:.+ in FlowTemplate", response.text) is not None
        )
        return is_not_match_type

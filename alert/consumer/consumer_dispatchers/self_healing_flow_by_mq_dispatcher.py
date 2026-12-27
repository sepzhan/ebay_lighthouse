import json
import logging
import time
from datetime import datetime

import requests
from django.conf import settings
from django.core.cache import cache
from django_redis import get_redis_connection
from drf_extension.auth import OauthClient
from pika.exceptions import AMQPChannelError, AMQPConnectionError
from requests import HTTPError
from requests.exceptions import Timeout

from utils.mq import MQClient
from utils.snow import SNowHandler
from utils.structure import DictStrAny

from ...models import Event
from .dispatcher import EventDispatcher

logger = logging.getLogger(__name__)


class FlowMqDispatcher(EventDispatcher):
    queue_name = settings.EVENT_FROM_LIGHTHOUSE_QUEUE
    queue_config = settings.EVENT_FROM_LIGHTHOUSE_MQ_CONFIG
    redis = get_redis_connection("default")

    def __init__(self) -> None:
        super().__init__(host=settings.LIGHTHOUSE_FLOW["host"], path=settings.LIGHTHOUSE_FLOW["path"]["event_type"])
        self.event_types = "event_types"
        self.client = MQClient(self.queue_name, self.queue_config)

    def _is_event_type_matched(self, event_type: str) -> bool:
        #  cache result
        event_types = self._get_event_types()
        logger.debug(
            f"event_type {event_type}, event_types {event_types}, " f"match result {event_type in event_types}"
        )
        res = event_type in event_types
        return res

    def _get_event_types(self) -> list[str | None]:
        if event_types := (cache.get(self.event_types)):
            logger.info("using cached event types")
            return event_types
        logger.info("event_types cache is expired, try to update from flow")
        try:
            headers = {"Authorization": f"Bearer {OauthClient().get_access_token()}"}
            response = requests.get(
                url=self.url,
                headers=headers,
                params={"in_use": True},
                verify=False,
                timeout=settings.COMMON_REQUESTS_TIMEOUT,
            )
        except Exception:
            logger.error("Fetch event type from Flow failed!")
            import traceback

            logger.error(traceback.format_exc())
            return []
        event_types = json.loads(response.text)
        cache.set(self.event_types, event_types, settings.CACHE_TIMEOUT)
        return event_types

    def should_dispatch(self, event: Event) -> bool:  # type: ignore[override]  # pylint: disable=arguments-differ
        if not self._is_event_type_matched(event.brief):
            event.change_event_status(Event.UNACK)
            logger.info(f"event {event.id} type is not matched, will be " f"unack in lighthouse.")
            return False
        return super().should_dispatch(event)

    def do_dispatch(self, data: DictStrAny, event: Event) -> None:
        """
        :param data:
        :param event:
        :return:
        """
        # /lighthouse_flow/api/v1/flow/flow-template/event_type/
        logger.info(f"sending event to lighthouse-flow" f"event id: {event.id}")
        logger.debug(f"data: {data}")

        # create incident ticket
        if not event.incident_ticket_t_id:
            try:
                incident_ticket_t_id = SNowHandler.create_incident_ticket_by_event(event)
                create_ticket_time = datetime.now().timestamp()
                event_data = {str(event.id): create_ticket_time}
                self.redis.hset(
                    settings.SNOW_INCIDENT_TICKET_TID_EVENT_INFO, incident_ticket_t_id, json.dumps(event_data)
                )
            except (HTTPError, Timeout) as exc:
                logger.warning(
                    f"event {event.id}, failed to create incident ticket,"
                    f"will be unack in lighthouse. Details: {exc}"
                )
                event.change_event_status(Event.UNACK)
                return
            except Exception:
                import traceback

                logger.error(
                    f"event {event.id}, failed to create incident ticket,"
                    f"will be unack in lighthouse. Details: "
                    f"{traceback.format_exc()}"
                )
                event.change_event_status(Event.UNACK)
                return
            else:
                # data["incident_ticket_no"] = incident_ticket_num
                # event.incident_ticket_no = incident_ticket_num
                data["incident_ticket_t_id"] = incident_ticket_t_id
                event.incident_ticket_t_id = incident_ticket_t_id
                event.save()
        try:
            self.client.publish(json.dumps(data))
            logger.info(f"send event to mq: {data}")
        except (AMQPConnectionError, AMQPChannelError) as exc:
            event.change_event_status(Event.UNACK)
            logger.error(
                f"connection lost reconnect after 1s. event {event.id}" f" will be unack in lighthouse. Details {exc}"
            )
            time.sleep(1)
            self.reset_client()
            logger.info(f"{__name__} consume alerts restart.")
        except Exception:
            event.change_event_status(Event.UNACK)
            import traceback

            logger.error(f"unknown error, reconnect after 1s. event {event.id}" f" will be unack in lighthouse.")
            logger.error(traceback.format_exc())
            time.sleep(1)
            self.reset_client()
            logger.info(f"{__name__} consume alerts restart.")
        else:
            event.change_event_status(Event.SELF_HEALING)
            logger.info(f"event {event.id} be accepted by self-healing")

    def reset_client(self) -> None:
        self.client.close()
        self.client = MQClient(self.queue_name, self.queue_config)

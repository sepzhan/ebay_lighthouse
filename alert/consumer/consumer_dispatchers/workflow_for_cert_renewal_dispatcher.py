import json
import logging
import time
from typing import Any

from dateutil.parser import parse
from django.conf import settings
from pika.exceptions import AMQPChannelError, AMQPConnectionError

from utils.mq import MQClient
from utils.structure import DictStrAny

from ...models import Event
from .dispatcher import Dispatcher

logger = logging.getLogger(__name__)


class CertRenewalDispatcher(Dispatcher):
    queue_name = settings.FLOW_CERT_RENEWAL_QUEUE
    queue_config = settings.WORKFLOW_EVENT_MQ_CONFIG
    event_type = "cert_renew"

    def __init__(self, **kwargs: Any) -> None:
        self.client = MQClient(self.queue_name, self.queue_config)
        super().__init__(**kwargs)

    def handle(self, event: Event) -> DictStrAny:  # type: ignore[override]  # pylint: disable=arguments-differ
        data = {
            "event_type": self.event_type,
            "hostname": event.hostname,
            "cert_name": self._get_cert_name(event),
            "partition": self._get_partition(event),
            "expire_time": self._get_expire_datetime(event),
        }
        return data

    def do_dispatch(self, data: DictStrAny, event: Event) -> None:

        logger.info(f"sending event to workflow for cert renewal " f"event id: {event.id}")
        logger.debug(f"data: {data}")

        try:
            self.client.publish(json.dumps(data))
            logger.info(f"send event to mq: {data}")
        except (AMQPConnectionError, AMQPChannelError) as exc:
            logger.error(
                f"connection lost reconnect after 1s. event {event.id} will be received in lighthouse. Details {exc}"
            )
            time.sleep(1)
            self.reset_client()
            logger.info(f"{__name__} consume alerts restart.")
        except Exception:
            import traceback

            logger.error(f"unknown error, reconnect after 1s. event {event.id} will be received in lighthouse.")
            logger.error(traceback.format_exc())
            time.sleep(1)
            self.reset_client()
            logger.info(f"{__name__} consume alerts restart.")
        else:
            event.change_event_status(Event.UNACK)
            logger.info(f"event {event.id} be accepted by cert renewal flow")

    def reset_client(self) -> None:
        self.client.close()
        self.client = MQClient(self.queue_name, self.queue_config)

    @staticmethod
    def _get_expire_datetime(event: Event) -> str:
        split_time = event.message.split("Expires at ")[-1]
        res_time = (" ").join(split_time.split()[0:5])
        return str(parse(res_time))

    @staticmethod
    def _get_partition(event: Event) -> str:
        return event.brief.split("/")[1]

    @staticmethod
    def _get_cert_name(event: Event) -> str:
        return event.brief.split(":")[0].split("/")[-1]

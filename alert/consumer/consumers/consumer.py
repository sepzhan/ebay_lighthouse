import logging
import time
from json.decoder import JSONDecodeError

from django.conf import settings
from django.db import connection
from pika.exceptions import AMQPChannelError, AMQPConnectionError

from utils.mq import MQClient
from utils.structure import DictStrAny

logger = logging.getLogger(__name__)

NO_DATA = "no data"


class LighthouseConsumer:
    def __init__(self, queue_name: str, mq_config: DictStrAny, consume_interval_seconds: int):
        self.queue_name = queue_name
        self.mq_config = mq_config
        self.client = MQClient(queue_name, mq_config)
        self.reconnect_seconds = settings.MQ_RECONNECT_SECONDS
        self.consume_times = settings.EACH_QUEUE_CONSUME_TIMES
        self.last_consume_time_stamp = 0.0
        self.consume_interval_seconds = consume_interval_seconds

    def run(self) -> None:
        logger.debug(f"{self.__class__.__name__} start to consume")
        while True:
            if NO_DATA == self.run_once():
                time.sleep(settings.MQ_CONSUME_INTERVAL_SECONDS)

    def run_particular_times_until_no_data(self, is_recreate_conn: bool = False) -> None:
        if is_recreate_conn:
            self.client.reset_connection()  # pylint: disable=no-member
        if (time.time() - self.last_consume_time_stamp) < (self.consume_interval_seconds):
            return

        logger.debug(f"{self.__class__.__name__} start to consume")
        for _ in range(self.consume_times):
            if NO_DATA == self.run_once():
                logger.debug(
                    f"No data yet, {self.__class__.__name__} " f"stop consume, next consumer will start consume"
                )
                return
        logger.debug(
            f"{self.__class__.__name__} stop consume because it already consume"
            f" {self.consume_times}, next consumer will consume"
        )

    def run_multiple_times(self, count: int, is_recreate_conn: bool = False) -> None:
        if is_recreate_conn:
            self.client.reset_connection()  # pylint: disable=no-member
        logger.debug(f"{self.__class__.__name__} start to consume")
        start_time = time.time()
        msgs_and_methods = self.client.get_particular_count_msg(count=count)
        msg_retrieve_time = time.time()
        for msg, method in msgs_and_methods:
            self.client.message_call_back(  # pylint: disable=redundant-keyword-arg
                method, msg, on_message=self.on_message
            )
            if msgs_and_methods:
                logger.info(
                    f"{self.__class__.__name__} retrieve {len(msgs_and_methods)} msgs cost: "
                    f"{start_time - msg_retrieve_time} seconds, "
                    f"handle {len(msgs_and_methods)} msgs cost: "
                    f"{time.time() - msg_retrieve_time} seconds"
                )
            logger.debug(
                f"finish consume {count} msgs, {self.__class__.__name__} "
                f"stop consume, next consumer will start consume"
            )

    def run_once(self) -> str | None:
        try:
            message, method = self.client.get_json()
            self.last_consume_time_stamp = time.time()
        except JSONDecodeError:
            logger.error("message can not be serialized by json.")
        except (AMQPConnectionError, AMQPChannelError):
            logger.error(f"connection lost reconnect after {self.reconnect_seconds}s...")
            time.sleep(self.reconnect_seconds)
            self.reset_client()
            logger.info(f"{self.__class__.__name__} consume alerts restart.")
        except Exception:
            import traceback

            logger.error(f"unknown error, reconnect after {self.reconnect_seconds}s...")
            logger.error(traceback.format_exc())
            time.sleep(self.reconnect_seconds)
            self.reset_client()
            logger.info(f"{self.__class__.__name__} consume alerts restart.")
        else:
            if message is None:
                return NO_DATA
            logger.info(f"{self.__class__.__name__} received message: {message}")
            try:
                self.client.message_call_back(  # pylint: disable=redundant-keyword-arg
                    method, message, on_message=self.on_message
                )
            except Exception:
                import traceback

                logger.error(f"{self.__class__.__name__} handle message error, " f"message: {message}")
                logger.error(traceback.format_exc())
        return None

    def reset_client(self) -> None:
        self.client.close()
        self.client = MQClient(self.queue_name, self.mq_config)

    def on_message(self, message: DictStrAny) -> None:
        if not connection.in_atomic_block:
            # close connection if connection is timeout
            connection.close_if_unusable_or_obsolete()
        try:
            self._on_message(message)
        except Exception as exc:
            import traceback

            logger.error(
                f"error happen during {self.__class__.__name__} handle msg: {message}, "
                f"detail: {traceback.format_exc()}"
            )
            raise exc

    def _on_message(self, message: DictStrAny) -> None:
        raise NotImplementedError()

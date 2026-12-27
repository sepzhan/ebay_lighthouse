from __future__ import annotations

import json
import logging
import os
import time
from functools import partial
from typing import Any, Callable, Dict, List, Tuple, no_type_check

import pika
from amqp import Message
from django.conf import settings
from django.utils.module_loading import import_string
from pika.adapters.blocking_connection import BlockingChannel
from pika.adapters.utils.connection_workflow import AMQPConnectorException
from pika.exceptions import AMQPConnectionError
from retry import retry

from utils.structure import DictStrAny

logger = logging.getLogger(__name__)


class MQClientBase:
    def get(self) -> str | bytes | None:
        raise NotImplementedError()

    def get_json(self) -> DictStrAny | None:
        message = self.get()
        if message is not None:
            return json.loads(message)
        return None

    def get_particular_count_msg(self, count: int) -> list[DictStrAny]:
        raise NotImplementedError()

    def consume(self, *args: Any, **kwargs: Any) -> None:
        raise NotImplementedError()

    def message_call_back(self, message: DictStrAny, on_message: Callable[..., None]) -> None:
        raise NotImplementedError()

    def publish(self, body: DictStrAny) -> None:
        raise NotImplementedError()

    def close(self) -> None:
        raise NotImplementedError()

    def __enter__(self) -> MQClientBase:
        return self

    def __exit__(self, exc_type: str, exc_val: str, exc_tb: str) -> None:
        self.close()


class RabbitMQClient(MQClientBase):
    def __init__(
        self,
        queue_name: str,
        conn_config: DictStrAny,
        routing_key: str | None = None,
        exchange: str = "amq.direct",
        exchange_type: str = "direct",
        arguments: DictStrAny | None = None,
    ) -> None:
        if routing_key is None:
            routing_key = queue_name
        self.host = conn_config["host"]
        self.port = conn_config["port"]
        self.user = conn_config["user"]
        self.pwd = conn_config["pwd"]
        self.vhost = conn_config["vhost"]
        self.exchange = exchange
        self.exchange_type = exchange_type
        self.routing_key = routing_key
        self.queue_name = queue_name
        self.arguments = arguments
        self._connection = None
        self._channel = None
        self._declared = False
        self._method = None  # type: pika.frame.Method

    @property
    def channel(self) -> BlockingChannel:
        if self._channel is None:
            self._channel = self.create_channel()
        if not self._declared:
            self.declare_queue()
        return self._channel

    @retry(exceptions=AMQPConnectorException, tries=3, delay=1, backoff=2)
    def create_channel(self) -> BlockingChannel:
        credentials = pika.PlainCredentials(self.user, self.pwd)
        self._connection = pika.BlockingConnection(
            pika.ConnectionParameters(self.host, self.port, self.vhost, credentials=credentials, heartbeat=600)
        )
        assert self._connection is not None
        channel = self._connection.channel()
        return channel

    def is_closed(self) -> bool:
        if self._connection is not None:
            return self._connection.is_closed
        return True

    @retry(exceptions=AMQPConnectionError, tries=3, delay=1, backoff=2)
    def declare_queue(self) -> None:
        assert self._channel is not None
        self._method = self._channel.queue_declare(queue=self.queue_name, durable=True, arguments=self.arguments)
        self._channel.queue_bind(exchange=self.exchange, queue=self._method.method.queue, routing_key=self.routing_key)
        self._channel.basic_qos(prefetch_count=1)
        self._declared = True

    def publish(self, body: bytes) -> None:  # type: ignore[override]  # pylint: disable=arguments-differ
        properties = pika.BasicProperties(delivery_mode=2)
        self.channel.basic_publish(
            exchange=self.exchange, routing_key=self.routing_key, body=body, properties=properties
        )

    def consume(self, on_message: Callable[..., None]) -> None:  # pylint: disable=arguments-differ
        self.channel.basic_qos(prefetch_count=1)
        self.channel.basic_consume(self._method.method.queue, partial(self.message_call_back, on_message=on_message))
        self.channel.start_consuming()

    def get(self) -> str | None:
        if self.is_closed():
            self.reset_connection()
        start_time = time.time()
        try:
            method_frame, _, body = self.channel.basic_get(self.queue_name)
        except Exception as exc:
            import traceback

            logger.error(f"{traceback.format_exc()}, time cost: {time.time() - start_time}")
            raise exc
        if method_frame:
            self.channel.basic_ack(method_frame.delivery_tag)
            return body
        return None

    def get_particular_count_msg(self, count: int) -> list[DictStrAny]:
        msgs = []
        start_time = time.time()
        consumed_count = 0
        for _ in range(count):
            if not (msg := self.get_json()):
                break
            consumed_count += 1
            msgs.append(msg)
        logger.debug(
            f"consumed count: {consumed_count} msg from mq: {self.queue_name}, "
            f"time cost: {time.time() - start_time}"
        )
        return msgs

    @staticmethod
    def message_call_back(  # type: ignore[override]  # pylint: disable=arguments-differ
        channel: BlockingChannel, method: Message, _: DictStrAny, body: DictStrAny, on_message: Callable[..., None]
    ) -> None:
        try:
            on_message(body)
            channel.basic_ack(delivery_tag=method.delivery_tag)
        except Exception:
            channel.basic_nack(delivery_tag=method.delivery_tag)
            raise

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def reset_connection(self) -> None:
        self._connection = None
        self._channel = None
        self._declared = False
        self._method = None


class RetryRabbitMQClient(RabbitMQClient):
    """
    When a message fails to be consumed, it is retried for N times, with a certain delay between retries.
    If the maximum number of retries is exceeded, the message is delivered to the error_queue
    """

    def __init__(
        self,
        queue_name: str,
        conn_config: DictStrAny,
        routing_key: str | None = None,
        exchange: str = "amq.direct",
        exchange_type: str = "direct",
        arguments: DictStrAny | None = None,
    ) -> None:
        super().__init__(queue_name, conn_config, routing_key, exchange, exchange_type, arguments)
        self.method, self.properties, self.body = None, None, None
        self.retry_exchange = settings.RETRY_EXCHANGE_NAME
        self.retry_queue = settings.RETRY_QUEUE_NAME
        self.error_exchange = settings.ERROR_EXCHANGE_NAME
        self.error_queue = settings.ERROR_QUEUE_NAME
        self.retry_times = settings.RETRY_TIMES
        self.retry_delay = settings.RETRY_INTERVAL_SECONDS

    def declare_queue(self) -> None:
        assert self._channel is not None
        self._channel.exchange_declare(self.error_exchange, exchange_type="topic", durable=True)
        self._channel.queue_declare(self.error_queue, durable=True)
        self._channel.queue_bind(self.error_queue, self.error_exchange, routing_key=self.routing_key)

        retry_arguments = {"x-dead-letter-exchange": self.exchange, "x-message-ttl": self.retry_delay * 1000}

        self._channel.exchange_declare(self.retry_exchange, exchange_type="topic", durable=True)
        self._channel.queue_declare(self.retry_queue, durable=True, arguments=retry_arguments)
        self._channel.queue_bind(self.retry_queue, self.retry_exchange, routing_key=self.routing_key)

        self._method = self._channel.queue_declare(queue=self.queue_name, durable=True, arguments=self.arguments)
        self._channel.queue_bind(exchange=self.exchange, queue=self._method.method.queue, routing_key=self.routing_key)
        self._channel.basic_qos(prefetch_count=1)

        self._declared = True

    def message_call_back(  # type: ignore[override]  # pylint: disable=arguments-differ
        self, method: Message, message: DictStrAny, on_message: Callable[..., None]
    ) -> None:
        try:
            on_message(message)
            assert self.channel is not None and method is not None
            self.channel.basic_ack(delivery_tag=method.delivery_tag)
        except Exception as exc:
            xdeaths = 0
            assert self.properties is not None
            if self.properties.headers is not None and "x-death" in self.properties.headers:
                xdeaths = self.properties.headers["x-death"][0]["count"]
            if xdeaths >= self.retry_times:
                self.channel.basic_publish(
                    exchange=self.error_exchange,
                    routing_key=method.routing_key,
                    body=self.body,
                    properties=self.properties,
                )
            else:
                self.channel.basic_publish(
                    exchange=self.retry_exchange,
                    routing_key=method.routing_key,
                    body=self.body,
                    properties=self.properties,
                )
            self.channel.basic_ack(delivery_tag=method.delivery_tag)
            raise exc

    def get_particular_count_msg(self, count: int) -> list[tuple[DictStrAny, Message]]:  # type: ignore
        msgs_and_methods = []
        start_time = time.time()
        consumed_count = 0
        for _ in range(count):
            msg, method = self.get_json()
            if not msg:
                break
            consumed_count += 1
            msgs_and_methods.append((msg, method))
        logger.debug(
            f"consumed count: {consumed_count} msg from mq: {self.queue_name}, "
            f"time cost: {time.time() - start_time}"
        )
        return msgs_and_methods

    def get_json(self) -> Tuple[DictStrAny | None, Message | None]:  # type: ignore
        try:
            message, method = self.get()
            if message is not None:
                return json.loads(message), method
            return None, None
        except Exception as exc:
            assert self.method is not None
            self.channel.basic_publish(
                exchange=self.error_exchange,
                routing_key=self.method.routing_key,
                body=self.body,
                properties=self.properties,
            )
            self.channel.basic_ack(delivery_tag=self.method.delivery_tag)
            raise exc

    def get(self) -> Tuple[str | None, Message | None]:  # type: ignore
        if self.is_closed():
            self.reset_connection()
        start_time = time.time()
        try:
            self.method, self.properties, self.body = self.channel.basic_get(self.queue_name)
        except Exception as exc:
            import traceback

            logger.error(f"{traceback.format_exc()}, time cost: {time.time() - start_time}")
            raise exc
        if self.method:
            return self.body, self.method
        return None, None


class MQClient(MQClientBase):
    @no_type_check
    def __new__(cls, *args: Any, **kwargs: Any) -> RabbitMQClient:
        mq_client_class = import_string(settings.MQ_CLIENT_CLASS)
        instance = mq_client_class(*args, **kwargs)
        return instance

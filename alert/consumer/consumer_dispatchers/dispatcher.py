from __future__ import annotations

import logging
from typing import Any

from django.conf import settings

from alert.models import Event
from alert.serializers import EventDispatchSerializer
from alert.utils.api import fetch_device
from lighthouse.settings import AP_DOWN_ALERT_TYPE
from network.models import Device
from utils.structure import DictStrAny

logger = logging.getLogger(__name__)


class Dispatcher:
    def __init__(self, **kwargs: Any) -> None:
        pass

    def dispatch(self, event: Event) -> None:
        """key function"""
        if self.should_dispatch(event):
            data = self.handle(event)
            self.do_dispatch(data, event)

    @staticmethod
    def should_dispatch(event: Event) -> bool:  # pylint: disable=unused-argument
        """judgment that if event should be dispatch"""
        return True

    def do_dispatch(self, data: DictStrAny, event: Event) -> None:
        """dispatch event"""
        raise NotImplementedError()

    @staticmethod
    def handle(event: Event) -> DictStrAny:
        """handle event before if dispatch"""
        return EventDispatchSerializer(event).data


class EventDispatcher(Dispatcher):
    def __init__(self, host: str, path: str, **kwargs: Any) -> None:
        super().__init__(**kwargs)
        self.url = f"{host}{path}"

    @staticmethod
    def should_dispatch(event: Event) -> bool:
        if event.severity == Event.HARMLESS:
            logger.info(f"Event: {event.id} won't be dispatched, because its severity is {Event.HARMLESS}")
            return False

        if event.brief == Event.UNCLASSIFIED:
            logger.info(f"event: {event.id} do not dispatch into flow, because its type is {event.brief}")
            return False

        if not event.is_first_alert:
            logger.info(f"event: {event.id} do not dispatch into flow, because it is not resolved yet")
            return False

        if device := fetch_device(hostname=event.hostname):
            if device.type == settings.UNDISPATCH_TO_SELF_HEALING_DEVIC_TYPES:
                logger.info(f"event: {event.id} do not dispatch into flow, because its device type is {device.type}")
                return False

            if (event.brief == AP_DOWN_ALERT_TYPE) and device.type != Device.Aruba_LWAP:
                logger.info(
                    f"event: {event.id} do not dispatch into flow, because it is "
                    f"{AP_DOWN_ALERT_TYPE} alert but its device type is not "
                    f"{Device.Aruba_LWAP}"
                )
                return False
        return True

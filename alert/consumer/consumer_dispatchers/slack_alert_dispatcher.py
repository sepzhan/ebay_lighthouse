import logging

import requests
from django.conf import settings

from utils.structure import DictStrAny

from ...models import Event
from ...serializers import EventNotificationSerializer
from .dispatcher import Dispatcher

logger = logging.getLogger(__name__)


class SlackDispatcher(Dispatcher):
    def __init__(self) -> None:
        host = settings.GNS_API_SETTINGS["slack"]["host"]
        path = settings.GNS_API_SETTINGS["slack"]["post_slack_message"]
        self.url = f"{host}{path}"
        self.token = settings.GNS_API_SETTINGS["slack"]["token"]
        self.sent = {"ok": True, "sent": 0}
        super().__init__()

    @property
    def headers(self) -> dict[str, str]:
        headers = {"content-type": "application/json", "Authorization": f"Bearer {self.token}"}
        return headers

    def _post_slack_msg(self, body: dict[str, str]) -> bool:
        try:
            response = requests.post(
                url=self.url, headers=self.headers, json=body, verify=False, timeout=settings.COMMON_REQUESTS_TIMEOUT
            )
            if not response.ok or not response.json()["ok"]:
                logger.warning(
                    f"error posting meesage to slack\n"
                    f"request url: {self.url}\n"
                    f"request body: {body}\n"
                    f"response: {response.content.decode()}\n"
                )
            else:
                return True
        except Exception:
            logger.warning(f"error posting meesage to slack\n" f"request url: {self.url}\n" f"request body: {body}")
            import traceback

            logger.error(traceback.format_exc())
        return False

    @staticmethod
    def should_dispatch(event: Event) -> bool:
        if (
            event.severity == Event.HARMLESS
            or event.recovered == Event.RECOVERED
            or event.brief == Event.UNCLASSIFIED
            or not event.is_first_alert
        ):
            return False

        if event.brief in settings.UNDISPATCH_TO_SLACK_ALERT_TYPES:
            return False

        for tag in list(event.tags.all()):
            if settings.GNS_API_SETTINGS["slack"]["channels"].get(tag.name) is not None:
                return True
        return False

    @staticmethod
    def handle(event: Event) -> DictStrAny:
        return EventNotificationSerializer(event).data

    def do_dispatch(self, data: DictStrAny, event: Event) -> None:
        for tag in data["tags"]:
            if settings.GNS_API_SETTINGS["slack"]["channels"].get(tag["name"]) is None:
                continue
            summary = f'{data["device_info"]["name"]} -- {data["brief"]}'
            description = f'{data["message"]}'
            body = {
                "channel": settings.GNS_API_SETTINGS["slack"]["channels"].get(tag["name"]),
                "text": f"Summary: {summary}\nDescription: {description}",
            }
            logger.info(f"sending slack message about event" f'event id: {data["id"]}')
            self.sent[tag["name"]] = self._post_slack_msg(body)
            if not self.sent[tag["name"]]:
                self.sent["ok"] = False
            else:
                self.sent["sent"] = self.sent["sent"] + 1

    def dispatch(self, event: Event) -> dict[str, bool | int]:  # type: ignore[override]
        if self.should_dispatch(event):
            data = self.handle(event)
            self.do_dispatch(data, event)
        return self.sent

import logging
from typing import Any

from alert.consumer.consumer_filters.filter import Filter
from alert.models import Event
from alert.utils.structures import EventResult

logger = logging.getLogger(__name__)


class FlowEventFilter(Filter[EventResult]):
    @staticmethod
    def filter(  # type: ignore[override]  # pylint: disable=arguments-differ
        event_result: EventResult, **kwargs: Any
    ) -> EventResult | None:
        event = Event.objects.get(id=event_result["event_id"])
        if event.is_handled_by_flow():
            logger.warning(f"event id: {event.id} already got the event result from Flow")
            return None
        if not event.flow_result_status_is_allowed(event_result["flow_result_status"]):
            logger.warning(
                f"event id: {event.id} wrong flow_result_status "
                f"change: {event.flow_result_status} --> "
                f"{event_result['flow_result_status']}"
            )

        return event_result

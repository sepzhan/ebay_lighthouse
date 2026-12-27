from operator import itemgetter

from alert.consumer.consumer_parsers.parser import Parser
from alert.utils.structures import EventResult


class FlowEventParser(Parser[EventResult]):
    @staticmethod
    def parse(message: EventResult) -> EventResult:  # type: ignore[override]  # pylint: disable=arguments-differ
        from_, event_id, flow_result_status = itemgetter("from", "event_id", "flow_result_status")(message)
        return EventResult(from_=from_, event_id=event_id, flow_result_status=flow_result_status)

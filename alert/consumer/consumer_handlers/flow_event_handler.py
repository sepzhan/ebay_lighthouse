import logging

from django.conf import settings

from alert.consumer.consumer_handlers.handler import Handler
from alert.models import Event
from alert.utils.structures import EventResult

logger = logging.getLogger(__name__)


class FlowEventHandler(Handler[EventResult]):
    @staticmethod
    def handle(event_result: EventResult) -> None:  # pylint: disable=arguments-differ
        """change event related fields"""
        event = Event.objects.filter(id=event_result["event_id"]).first()
        assert event is not None
        operation_history = event.get_operation_history(event_result["flow_result_status"], settings.OPERATOR_NAME)
        event.last_operator = settings.OPERATOR_NAME
        event.operation_history = operation_history
        old_operation_status = event.operation_status
        if event_result["flow_result_status"] in Event.ABNORMAL_STATES:
            event.operation_status = Event.UNACK
            event.incident_ticket_no = ""
            event.incident_ticket_t_id = ""
        elif event_result["flow_result_status"] == Event.DONE:
            event.operation_status = Event.RESOLVED
        else:
            logger.error(f"Unknown flow_result_status: " f'{event_result["flow_result_status"]}')
            return
        event.flow_result_status = event_result["flow_result_status"]
        time_cost_field = event.operation_time_cost_mapping[(old_operation_status, event.operation_status)]
        time_cost = event.calculate_time_cost(time_cost_field)
        setattr(event, time_cost_field, time_cost)
        event.save()

import os
from logging import LogRecord

from celery._state import get_current_task
from pythonjsonlogger import jsonlogger

k8s_env = {
    "logname": "application-log",
    "k8s-application": os.environ.get("app_name"),
    "k8s-component": os.environ.get("component_name"),
    "k8s-environment": os.environ.get("env"),
    "k8s-node": os.environ.get("node_name"),
    "k8s-pod": os.environ.get("pod_name"),
    "k8s-namespace": os.environ.get("pod_namespace"),
}

JsonLog = dict[str, str | int | float | None]


class JSONFormatter(jsonlogger.JsonFormatter):
    def format(self, record: LogRecord) -> str:
        task = get_current_task()
        if task and task.request:
            record.__dict__.update(task_id=task.request.id, task_name=task.name)
        return super().format(record)

    def process_log_record(self, log_record: JsonLog) -> JsonLog:
        self.remove_fields(log_record)
        return log_record

    def remove_fields(self, log_record: JsonLog) -> None:
        log_record.pop("request", None)
        log_record.pop("server_time", None)

    def add_fields(self, log_record: JsonLog, record: JsonLog, message_dict: JsonLog) -> None:
        super().add_fields(log_record, record, message_dict)
        log_record.update(k8s_env)
        log_record["msg"] = log_record.pop("message")

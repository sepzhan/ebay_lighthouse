from django.conf import settings
from django.utils.module_loading import import_string

from utils.heart_beat import Heartbeat


class Consumer:
    consumers = [import_string(dispatcher)() for dispatcher in settings.CONSUMERS]
    heartbeat = Heartbeat()

    @classmethod
    def run(cls) -> None:
        while True:
            for consumer in cls.consumers:
                cls.heartbeat.pulsate()
                consumer.run_particular_times_until_no_data()

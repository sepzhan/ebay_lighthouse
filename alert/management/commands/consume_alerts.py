from typing import Any

from django.core.management.base import BaseCommand

from alert.consumer.consumer import Consumer


class Command(BaseCommand):
    help = "consume alerts and events from MQ"

    def handle(self, *args: Any, **options: Any) -> None:
        Consumer().run()

from typing import Any

from django.core.management.base import BaseCommand

from net_tools.consumer import MacTableConsumer


class Command(BaseCommand):
    help = "consume mac data from MQ"

    def handle(self, *args: Any, **options: Any) -> None:
        MacTableConsumer().run()

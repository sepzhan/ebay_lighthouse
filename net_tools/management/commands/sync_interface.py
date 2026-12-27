from typing import Any

from django.core.management.base import BaseCommand

from net_tools.consumer import InterfaceTableConsumer


class Command(BaseCommand):
    help = "consume interface data from MQ"

    def handle(self, *args: Any, **options: Any) -> None:
        InterfaceTableConsumer().run()

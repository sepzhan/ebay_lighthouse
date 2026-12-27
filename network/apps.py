from typing import Any, Callable

from django.apps import AppConfig
from django.db.models import Model
from django.db.models.signals import (
    ModelSignal,
    m2m_changed,
    post_delete,
    post_save,
    pre_save,
)
from mypy_extensions import Arg, KwArg

from lighthouse.settings import TRACE_MODELS


def sender_connect_receiver(
    signal: ModelSignal, sender: str, receiver: Callable[[Arg(Model, "sender"), KwArg(Any)], None]
) -> None:
    signal.connect(receiver, sender=sender)


class NetworkConfig(AppConfig):
    name = "network"

    def ready(self) -> None:
        model_senders = TRACE_MODELS

        from network.signals import (  # pylint: disable=import-outside-toplevel
            m2m_changed_receiver,
            post_delete_receiver,
            post_save_receiver,
            pre_save_receiver,
        )

        for sender in model_senders:
            sender_connect_receiver(signal=pre_save, sender=sender, receiver=pre_save_receiver)

            sender_connect_receiver(signal=post_save, sender=sender, receiver=post_save_receiver)

            sender_connect_receiver(signal=post_delete, sender=sender, receiver=post_delete_receiver)

            sender_connect_receiver(signal=m2m_changed, sender=sender, receiver=m2m_changed_receiver)

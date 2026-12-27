from typing import Generic, TypeVar

from ...utils.structures import Alert, EventResult

T = TypeVar("T", Alert, EventResult)


class Handler(Generic[T]):
    def handle(self, alert: T) -> T | None:
        raise NotImplementedError

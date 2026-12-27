from typing import Any, Generic, TypeVar

from alert.utils.structures import Alert, EventResult

T = TypeVar("T", Alert, EventResult)


class Filter(Generic[T]):
    def filter(self, alert: T, **kwargs: Any) -> T | None:
        raise NotImplementedError

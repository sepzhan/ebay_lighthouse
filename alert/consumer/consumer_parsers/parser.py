from typing import Generic, TypeVar

from alert.utils.structures import Alert, EventResult
from utils.structure import DictStrAny

T = TypeVar("T", Alert, EventResult)


class Parser(Generic[T]):
    def parse(self, message: DictStrAny) -> T | None:
        raise NotImplementedError

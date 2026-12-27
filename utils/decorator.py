import json
import logging
import os
from functools import wraps
from typing import Callable, ParamSpec, TypeVar

from gns_api.redis_handler import RedisHandler

logger = logging.getLogger(__name__)

P = ParamSpec("P")
R = TypeVar("R")


def single_task(timeout: int | None = None) -> Callable[[Callable[P, R]], Callable[P, None]]:
    def middler(func: Callable[P, R]) -> Callable[P, None]:
        task_name = func.__name__
        key = f"{task_name}.lock"

        @wraps(func)
        def inner(*args: P.args, **kwargs: P.kwargs) -> None:
            # try to acquire lock
            task_info = {"cur_node": os.environ.get("node_name", "null"), "cur_pod": os.environ.get("pod_name", "null")}
            # try to get lock
            cur_task_info = RedisHandler.get_or_set_single_lock_with_timeout(
                key, json.dumps(task_info), lock_timeout=timeout
            )
            if cur_task_info is None:
                try:
                    func(*args, **kwargs)
                except Exception as exc:
                    raise exc
                finally:
                    # release lock
                    RedisHandler.release_lock(key, json.dumps(task_info))
            else:
                cur_task_info = json.loads(cur_task_info)
                logger.info(
                    f"task: {task_name} already be run in the "
                    f'cluster: {cur_task_info["cur_node"]}, '
                    f'Pod: {cur_task_info["cur_pod"]}'
                )

        return inner

    return middler

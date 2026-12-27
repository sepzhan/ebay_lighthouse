import json
import logging
from threading import local
from typing import Any, Callable, Optional, no_type_check

from django.conf import settings
from django.http.request import HttpRequest
from django.http.response import HttpResponse, JsonResponse
from django.utils.deprecation import MiddlewareMixin
from responses import DELETE, GET

import lighthouse.const
from lighthouse.settings import TRACE_LOG_IGNORE_METHODS

logger = logging.getLogger(__name__)


@no_type_check
class SSOMiddleware:
    @no_type_check
    def __init__(self, get_response: Optional[Callable[[HttpRequest], HttpResponse]]):
        self.get_response = get_response

    @no_type_check
    def __call__(self, request: HttpRequest) -> HttpResponse | JsonResponse:
        assert self.get_response is not None
        if request.path.startswith(f"/{lighthouse.const.PROJECT_NAME}/api/v1/login") or request.path.startswith(
            f"/{lighthouse.const.PROJECT_NAME}/api/v1/livenessprobe"
        ):
            response = self.get_response(request)
            return response
        user_data = request.session.get("user")
        assert user_data is not None
        request.user_data = json.loads(user_data)
        response = self.get_response(request)
        return response


@no_type_check
class TraceLogMiddleware(MiddlewareMixin):
    # target_obj = None
    user: str | None = None
    method: str | None = None
    path_info: str | None = None
    body: bytes | None = None
    ignore_methods = TRACE_LOG_IGNORE_METHODS

    @no_type_check
    def process_request(self, request: HttpRequest) -> Callable[[HttpRequest], None]:
        self._extract_info_from_request(request)

    @no_type_check
    def process_response(self, request: HttpRequest, response: JsonResponse) -> JsonResponse:
        if self.method in self.ignore_methods:
            return response
        log_info = f"Request: \n" f"[User]: {self.user} \n" f"[Method]: {self.method} \n" f"[Path]: {self.path_info} \n"
        if hasattr(request, "auth"):
            log_info += f"[Auth]: {request.auth} \n"
        if self.method not in [DELETE, GET]:
            assert self.body is not None
            log_info += f"[Body]: {self.body.decode()} \n"

        log_info += f"Response: {response}"
        logger.info(log_info)
        return response

    @no_type_check
    def _extract_info_from_request(self, request: HttpRequest) -> None:
        self.method = request.method
        if self.method in self.ignore_methods:
            return

        self.path_info = request.path
        self.user = request.META.get("HTTP_USER", "unknow")
        self.body = request.body


# below is ThreadLocalUserMiddleware definition

USER_ATTR_NAME = getattr(settings, "LOCAL_USER_ATTR_NAME", "_current_user")

_thread_locals = local()


@no_type_check
def _do_set_current_user(user_fun: Callable[[Any], Optional[str]]) -> None:
    setattr(
        _thread_locals, USER_ATTR_NAME, user_fun.__get__(user_fun, local)  # pylint: disable=unnecessary-dunder-call
    )  # __get__ is set a input param for lambada func


@no_type_check
def _set_current_user(user: str | None = None) -> None:
    """
    Sets current user in local thread.

    Can be used as a hook e.g. for shell jobs (when request object is not
    available).
    """
    _do_set_current_user(lambda self: user)


@no_type_check
class ThreadLocalUserMiddleware:
    def __init__(self, get_response: Optional[Callable[[HttpRequest], HttpResponse]]):
        self.get_response = get_response

    def __call__(self, request: HttpRequest) -> HttpResponse:
        # request.user closure; asserts laziness;
        # memorization is implemented in
        # request.user (non-data descriptor)
        _do_set_current_user(lambda self: request.META.get("HTTP_USER", "Unknown User"))
        assert self.get_response is not None
        response = self.get_response(request)
        _do_set_current_user(lambda self: None)
        return response


def get_current_request_user() -> str | None:
    current_user = getattr(_thread_locals, USER_ATTR_NAME, None)
    if callable(current_user):
        return current_user()
    return current_user


def get_current_user() -> str:
    if current_user := get_current_request_user():
        return current_user
    return lighthouse.const.PROJECT_NAME

from collections import OrderedDict
from typing import Any, no_type_check

from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response


class DefaultPagination(PageNumberPagination):
    page_size_query_param = "pageSize"
    max_page_size = 1000
    page_size = 10

    @no_type_check
    def get_paginated_response(self, data: Any) -> Response:
        return Response(
            OrderedDict(
                [
                    ("count", self.page.paginator.count),
                    ("current", int(self.request.query_params.get(self.page_query_param, 1))),
                    ("pageSize", self.get_page_size(self.request)),
                    ("results", data),
                ]
            )
        )

    def get_paginated_response_schema(self, schema: dict[str, Any]) -> dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "count": {
                    "type": "integer",
                    "example": 123,
                },
                "current": {
                    "type": "integer",
                    "example": 1,
                },
                "pageSize": {
                    "type": "integer",
                    "example": 1,
                },
                "results": schema,
            },
        }

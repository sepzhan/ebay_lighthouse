from __future__ import annotations

from django.db.models import Model
from django.db.models.query import QuerySet
from django_filters import rest_framework as filters


class IntegerListFilter(filters.Filter):
    def filter(self, qs: QuerySet[Model], value: str | None) -> QuerySet[Model]:
        if value is not None and value != "":
            integers = [int(v) for v in value.split(",")]
            return qs.filter(**{f"{self.field_name}__{self.lookup_expr}": integers})
        return qs

from typing import Any, Mapping

from sqlalchemy import Select


def apply_string_filter(query: Select, column, value: str | None):
    if value:
        return query.where(column.ilike(f"%{value.strip()}%"))
    return query


def apply_bool_filter(query: Select, column, value: bool | None):
    if value is not None:
        return query.where(column.is_(value))
    return query


def apply_enum_filter(query: Select, column, value: Any | None):
    if value is not None:
        return query.where(column == value)
    return query

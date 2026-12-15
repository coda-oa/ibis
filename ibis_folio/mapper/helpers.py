from collections.abc import Iterable
from datetime import date
from decimal import Decimal, InvalidOperation

from ibis_folio.client import JsonObject

TAG_PREFIX = "ibis:"


def index(records: Iterable[JsonObject]) -> dict[str, JsonObject]:
    result: dict[str, JsonObject] = {}
    for record in records:
        record_id = record.get("id")
        if record_id is not None:
            result[str(record_id)] = record
    return result


def tags(record: JsonObject) -> tuple[str, ...]:
    raw_tags = record.get("tags")
    if not isinstance(raw_tags, dict):
        return ()
    tag_list = raw_tags.get("tagList")
    if not isinstance(tag_list, list):
        return ()
    return tuple(str(tag) for tag in tag_list)


def _tags_for_key(record: JsonObject, key: str) -> list[str]:
    values: list[str] = []
    prefix = f"{TAG_PREFIX}{key}="
    for tag in tags(record):
        if tag.startswith(prefix):
            value = tag[len(prefix) :].strip()
            if value:
                values.append(value)
    return values


def tag_values(line: JsonObject, order: JsonObject | None, key: str) -> list[str]:
    line_values = _tags_for_key(line, key)
    if line_values:
        return line_values
    if order is None:
        return []
    return _tags_for_key(order, key)


def tag_value(line: JsonObject, order: JsonObject | None, key: str) -> str | None:
    values = tag_values(line, order, key)
    return values[0] if values else None


def date_part(value: object) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    return value[:10]


def iso_date(value: object) -> date | None:
    part = date_part(value)
    if part is None:
        return None
    try:
        return date.fromisoformat(part)
    except ValueError:
        return None


def decimal(value: object) -> Decimal | None:
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except InvalidOperation, ValueError:
        return None


def normalize_type(value: object) -> str:
    return str(value or "").strip().casefold()

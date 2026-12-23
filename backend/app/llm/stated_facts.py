"""Wire format for extraction calls: a list of stated facts instead of a wide nullable object.

Structured outputs on Claude 5.5-and-earlier models cap a request at 24 optional parameters and
16 parameters with union types (a nullable field is a union). ListingFacts alone has 28
nullable fields, so the schema sent to the API is deliberately narrow:

    {"facts": [{"field": "<one of the target's field names>", "value": "<text>"}]}

Every property is required and nothing is nullable, so the schema stays within limits however
many fields the target grows. An unstated fact is simply absent from the list. Field types,
allowed enum values and descriptions are generated from the target model into the system
prompt, and each value is validated against the target field in code: an invalid value is
dropped and logged, it never invalidates the other facts.
"""

import re
import types
from datetime import date
from enum import Enum, StrEnum
from functools import cache
from typing import Any, TypeVar, Union, get_args, get_origin

from pydantic import BaseModel, TypeAdapter, ValidationError, create_model

from app.core.logging import get_logger

logger = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)

_EMPTY = {"", "null", "none", "unknown", "n/a", "-"}


@cache
def wire_schema(target: type[BaseModel]) -> type[BaseModel]:
    """`{"facts": [{"field": <enum of target fields>, "value": str}]}` for `target`."""
    field_enum = StrEnum(f"{target.__name__}Field", {name: name for name in target.model_fields})  # type: ignore[misc]
    item = create_model(f"{target.__name__}Fact", field=(field_enum, ...), value=(str, ...))
    return create_model(f"{target.__name__}Stated", facts=(list[item], ...))  # type: ignore[valid-type]


@cache
def field_glossary(target: type[BaseModel]) -> str:
    """One line per field: name, expected value format and description, for the system prompt."""
    lines = []
    for name, info in target.model_fields.items():
        line = f"- {name}: {_describe(_value_type(info.annotation))}"
        if info.description:
            line += f". {info.description}"
        lines.append(line)
    return "\n".join(lines)


def to_model(target: type[T], stated: BaseModel) -> T:
    """Validate each stated fact against its target field; keep the valid ones."""
    values: dict[str, Any] = {}
    for fact in getattr(stated, "facts", []):
        name, raw = str(fact.field), fact.value.strip()
        if raw.lower() in _EMPTY:
            continue
        value = _coerce(target, name, raw)
        if value is None:
            logger.warning("llm_fact_dropped", schema=target.__name__, field=name, value=raw[:80])
            continue
        values[name] = value
    return target.model_validate(values)


def _coerce(target: type[BaseModel], name: str, raw: str) -> Any:
    adapter = _adapter(target, name)
    # As given; then lowercased (enum spellings can differ in case); then without digit grouping.
    for candidate in (raw, raw.lower(), re.sub(r"(?<=\d)[\s_.,'](?=\d{3}\b)", "", raw)):
        try:
            return adapter.validate_python(candidate)
        except ValidationError:
            continue
    return None


@cache
def _adapter(target: type[BaseModel], name: str) -> TypeAdapter[Any]:
    return TypeAdapter(_value_type(target.model_fields[name].annotation))


def _value_type(annotation: Any) -> Any:
    """`X | None` -> `X`."""
    if get_origin(annotation) in (Union, types.UnionType):
        args = [arg for arg in get_args(annotation) if arg is not type(None)]
        if len(args) == 1:
            return args[0]
    return annotation


def _describe(kind: Any) -> str:
    if isinstance(kind, type) and issubclass(kind, Enum):
        return "one of " + ", ".join(str(member.value) for member in kind)
    if kind is int:
        return "whole number, digits only"
    if kind is date:
        return "date as YYYY-MM-DD"
    return "text"

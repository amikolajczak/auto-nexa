"""Stated-facts wire format: structured-output limits and per-fact validation."""

from datetime import date
from typing import Any

import pytest
from pydantic import BaseModel

from app.domain.enums import Fuel, Transmission
from app.llm.contracts import FilterExtraction, IntentDecision, ListingFacts
from app.llm.stated_facts import field_glossary, to_model, wire_schema

# Claude 5.5-and-earlier structured-output limits, per request.
MAX_OPTIONAL = 24
MAX_UNION = 16


def _count(schema: dict[str, Any]) -> tuple[int, int]:
    """(optional properties, properties with a union type) across the schema and its $defs."""
    optional = unions = 0
    objects = [schema, *schema.get("$defs", {}).values()]
    for obj in objects:
        required = set(obj.get("required", []))
        for name, prop in obj.get("properties", {}).items():
            optional += name not in required
            unions += "anyOf" in prop or "oneOf" in prop or isinstance(prop.get("type"), list)
    return optional, unions


@pytest.mark.parametrize(
    "schema", [IntentDecision, wire_schema(ListingFacts), wire_schema(FilterExtraction)], ids=lambda s: s.__name__
)
def test_every_schema_sent_to_the_api_fits_structured_output_limits(schema: type[BaseModel]) -> None:
    optional, unions = _count(schema.model_json_schema())

    assert optional <= MAX_OPTIONAL
    assert unions <= MAX_UNION


def test_wire_schema_has_no_optional_or_nullable_fields_at_all() -> None:
    assert _count(wire_schema(ListingFacts).model_json_schema()) == (0, 0)


def _stated(target: type[BaseModel], **facts: str) -> BaseModel:
    items = [{"field": name, "value": value} for name, value in facts.items()]
    return wire_schema(target).model_validate({"facts": items})


def test_values_are_validated_against_the_target_field_types() -> None:
    stated = _stated(
        ListingFacts, make="Seat", year="2015", fuel="DIESEL", price="19 000", first_registration_date="2015-03-01"
    )

    facts = to_model(ListingFacts, stated)

    assert facts.make == "Seat"
    assert facts.year == 2015
    assert facts.fuel is Fuel.DIESEL
    assert facts.price == 19000
    assert facts.first_registration_date == date(2015, 3, 1)


def test_an_invalid_value_is_dropped_without_losing_the_others() -> None:
    facts = to_model(ListingFacts, _stated(ListingFacts, year="around 2015", transmission="Automatic"))

    assert facts.year is None
    assert facts.transmission is Transmission.AUTOMATIC


def test_placeholder_values_count_as_unstated() -> None:
    facts = to_model(FilterExtraction, _stated(FilterExtraction, make="null", city="unknown"))

    assert facts == FilterExtraction()


def test_unknown_field_names_are_rejected_by_the_schema() -> None:
    with pytest.raises(ValueError):
        _stated(FilterExtraction, horsepower="150")


def test_glossary_describes_types_enum_values_and_descriptions() -> None:
    glossary = field_glossary(ListingFacts)

    assert "- year: whole number, digits only. Production year" in glossary
    assert "- fuel: one of petrol, diesel, hybrid, electric, lpg, cng" in glossary
    assert "- first_registration_date: date as YYYY-MM-DD" in glossary
    assert len(glossary.splitlines()) == len(ListingFacts.model_fields)

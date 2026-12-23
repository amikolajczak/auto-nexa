import pytest

from app.catalog.resolve import choices_for_field, format_choices, infer_generation_from_text, resolve_value
from app.graphs.nodes.route import merge_draft, next_sell_step


def test_resolve_generation_partial():
    draft = {"make": "Seat", "model": "Leon"}
    assert resolve_value("generation", "III", draft) == "III (2012-2020)"
    assert resolve_value("generation", "2012", draft) == "III (2012-2020)"
    assert resolve_value("generation", "IV (2020-)", draft) == "IV (2020-)"


def test_resolve_enum_aliases():
    assert resolve_value("fuel", "benzyna") == "petrol"
    assert resolve_value("drivetrain", "na przód") == "fwd"
    assert resolve_value("drivetrain", "4x4") == "awd"
    assert resolve_value("transmission", "automat") == "automatic"


def test_merge_resolves_partial_generation():
    draft = merge_draft(
        None,
        {"make": "Seat", "model": "Leon", "generation": "III"},
    )
    assert draft.generation == "III (2012-2020)"


def test_sell_ask_lists_generation_choices():
    draft = merge_draft(None, {"make": "Seat", "model": "Altea", "year": 2010})
    # Fill required until generation is first missing — make/model set, generation empty
    out = next_sell_step(draft, "pl")
    assert out["missing_fields"][0] == "generation"
    assert "I (2004-2015)" in out["assistant_message"]
    assert "Dostępne opcje" in out["assistant_message"]


def test_choices_for_fuel_localized():
    pl = choices_for_field("fuel", {}, lang="pl")
    en = choices_for_field("fuel", {}, lang="en")
    assert "Benzyna" in pl
    assert "Petrol" in en
    assert "Benzyna" in format_choices(pl)


@pytest.mark.parametrize(
    ("text", "make", "model", "expected"),
    [
        ("Sprzedam VW Golfa VII z 2016", "Volkswagen", "Golf", "VII (2012-2020)"),
        ("Selling my 2016 Golf VIII", "Volkswagen", "Golf", "VIII (2019-)"),  # not VII
        ("Sprzedam BMW serii 3 F30 z 2014", "BMW", "Seria 3", "F30 (2011-2019)"),
        ("Golf z 2016 roku", "Volkswagen", "Golf", None),  # a year does not name a generation
        ("I want to sell my Tesla Model 3", "Tesla", "Model 3", None),  # "I" is not generation I
        ("golf vii", "Volkswagen", "Golf", None),  # codes keep their case
    ],
)
def test_a_generation_is_inferred_only_when_the_text_names_its_code(
    text: str, make: str, model: str, expected: str | None
) -> None:
    assert infer_generation_from_text(text, make, model) == expected

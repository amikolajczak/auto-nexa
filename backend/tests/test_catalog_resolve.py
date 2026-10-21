from app.catalog.resolve import choices_for_field, format_choices, resolve_value
from app.graphs.nodes.route import emit_sell, merge_draft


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
    out = emit_sell({"lang": "pl", "draft": draft, "raw": {}})
    assert out["missing_fields"][0] == "generation"
    assert "I (2004-2015)" in out["assistant_message"]
    assert "Dostępne opcje" in out["assistant_message"]


def test_choices_for_fuel_localized():
    pl = choices_for_field("fuel", {}, lang="pl")
    en = choices_for_field("fuel", {}, lang="en")
    assert "Benzyna" in pl
    assert "Petrol" in en
    assert "Benzyna" in format_choices(pl)

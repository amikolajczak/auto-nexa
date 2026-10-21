from app.graphs.i18n_msgs import field_label, msg
from app.graphs.nodes.route import REQUIRED_SELL_FIELDS, compute_missing, emit_sell, merge_draft
from app.llm.claude_client import _stub_response
from app.schemas.copilot import ListingDraft


def _full_sell_payload(**overrides):
    base = {
        "make": "Seat",
        "model": "Altea",
        "generation": "I (2004-2015)",
        "year": 2012,
        "mileage": 1000,
        "fuel": "diesel",
        "engine_capacity_cc": 1900,
        "engine_power_hp": 105,
        "transmission": "manual",
        "drivetrain": "fwd",
        "body_type": "hatchback",
        "price": 10000,
        "vin": "ABC12345678901234",
        "plate_number": "WW12345",
        "first_registration_date": "2012-06-15",
        "first_registration_country": "Polska",
        "current_registration_country": "Polska",
        "vehicle_condition": "used",
        "damage_status": "undamaged",
        "steering": "lhd",
        "seller_type": "private",
        "offer_type": "sale",
        "city": "Warszawa",
        "voivodeship": "mazowieckie",
        "description": "Opis testowy",
        "title": "Seat Altea 2012",
    }
    base.update(overrides)
    return base


def test_stub_sell_extracts_fields():
    raw = _stub_response("Sprzedam Seat Altea 2012, 180 tys km, diesel, 19 tys")
    assert raw["intent"] == "sell_listing"
    draft = raw["listing_draft"]
    assert draft["make"] == "Seat"
    assert draft["model"] == "Altea"
    assert draft["year"] == 2012
    assert draft["fuel"] == "diesel"
    assert draft["price"] == 19000
    assert "vin" in raw["missing_fields"]


def test_stub_buy_filters():
    raw = _stub_response("Kupię do 100 tys od 2020 benzyna")
    assert raw["intent"] == "buy_search"
    assert raw["filters"]["year_min"] == 2020
    assert raw["filters"]["price_max"] == 100000
    assert raw["filters"]["fuel"] == "petrol"


def test_merge_and_missing():
    draft = merge_draft(None, {"make": "Seat", "model": "Altea", "year": 2012})
    missing = compute_missing(draft)
    assert "vin" in missing
    assert "mileage" in missing
    assert "city" in missing
    full = merge_draft(draft, _full_sell_payload())
    assert compute_missing(ListingDraft.model_validate(full.model_dump())) == []
    assert set(REQUIRED_SELL_FIELDS).issubset(set(full.model_dump()))


def test_sell_ask_field_localized():
    assert field_label("pl", "drivetrain") == "napęd"
    assert field_label("en", "drivetrain") == "drivetrain"
    draft = merge_draft(None, _full_sell_payload(drivetrain=None))
    assert compute_missing(draft) == ["drivetrain"]
    out_pl = emit_sell({"lang": "pl", "draft": draft, "raw": {"assistant_message": "Please provide drivetrain"}})
    assert out_pl["assistant_message"] == msg(
        "pl",
        "sell_ask_choices",
        field="napęd",
        choices="Na przód, Na tył, 4x4",
    )
    out_en = emit_sell({"lang": "en", "draft": draft, "raw": {}})
    assert "Front-wheel drive" in out_en["assistant_message"]
    assert "drivetrain" in out_en["assistant_message"].lower() or "Drivetrain" in field_label("en", "drivetrain")

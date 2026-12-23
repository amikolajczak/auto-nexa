"""Cross-field rules of a listing (ADR 0008): NULL means "does not apply", never a placeholder."""

from datetime import date, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models.listing import Listing
from tests.factories import auth_headers, listing_payload, make_listing, make_user

NO_REGISTRATION = {
    "plate_number": None,
    "first_registration_date": None,
    "first_registration_country": None,
    "current_registration_country": None,
}


def _create(client: TestClient, db: Session, **overrides: Any) -> tuple[int, dict]:
    user = make_user(db)
    res = client.post("/api/listings", json=listing_payload(**overrides), headers=auth_headers(user))
    return res.status_code, res.json()


def test_electric_car_has_no_engine_capacity(client: TestClient, db_session: Session) -> None:
    status, body = _create(client, db_session, fuel="electric", engine_capacity_cc=None)

    assert status == 201
    assert body["engine_capacity_cc"] is None
    assert db_session.get(Listing, body["id"]).engine_capacity_cc is None  # type: ignore[union-attr]


@pytest.mark.parametrize(
    ("overrides", "issue"),
    [
        ({"fuel": "electric", "engine_capacity_cc": 1600}, ("capacity_not_for_electric", "engine_capacity_cc")),
        ({"fuel": "diesel", "engine_capacity_cc": None}, ("capacity_required", "engine_capacity_cc")),
        ({"engine_capacity_cc": 0}, ("greater_than_equal", "engine_capacity_cc")),
        ({"vehicle_condition": "used", **NO_REGISTRATION}, ("registration_required", "first_registration_date")),
        (
            {"first_registration_date": str(date.today() + timedelta(days=30))},
            ("registration_in_future", "first_registration_date"),
        ),
        (
            {"year": 2015, "first_registration_date": "2012-05-01"},
            ("registration_before_year", "first_registration_date"),
        ),
    ],
)
def test_inconsistent_listings_are_rejected(
    client: TestClient, db_session: Session, overrides: dict, issue: tuple[str, str]
) -> None:
    status, body = _create(client, db_session, **overrides)

    # Each broken rule is reported with its code and the field it concerns (ADR 0012).
    assert status == 422
    assert issue in {(item["type"], item["loc"][-1]) for item in body["detail"]}


def test_every_broken_rule_is_reported_at_once(client: TestClient, db_session: Session) -> None:
    status, body = _create(client, db_session, fuel="diesel", engine_capacity_cc=None, **NO_REGISTRATION)

    assert status == 422
    assert {item["type"] for item in body["detail"]} == {"capacity_required", "registration_required"}
    assert {item["loc"][-1] for item in body["detail"] if item["type"] == "registration_required"} == {
        "first_registration_date",
        "first_registration_country",
        "current_registration_country",
    }


def test_new_car_needs_no_registration(client: TestClient, db_session: Session) -> None:
    status, body = _create(client, db_session, vehicle_condition="new", mileage=0, **NO_REGISTRATION)

    assert status == 201
    assert {key: body[key] for key in NO_REGISTRATION} == NO_REGISTRATION


def test_vin_is_normalised(client: TestClient, db_session: Session) -> None:
    status, body = _create(client, db_session, vin="  vsszzz5fzfr000001 ")

    assert status == 201
    assert body["vin"] == "VSSZZZ5FZFR000001"


def test_patch_is_validated_against_the_resulting_listing(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    listing = make_listing(db_session, owner, fuel="diesel", engine_capacity_cc=1968)
    url, headers = f"/api/listings/{listing.id}", auth_headers(owner)

    only_fuel = client.patch(url, json={"fuel": "electric"}, headers=headers)
    fuel_and_capacity = client.patch(url, json={"fuel": "electric", "engine_capacity_cc": None}, headers=headers)

    assert only_fuel.status_code == 422  # valid field by field, inconsistent as a listing
    assert fuel_and_capacity.status_code == 200
    assert fuel_and_capacity.json()["engine_capacity_cc"] is None


@pytest.mark.parametrize("patch", [{"price": "-1"}, {"year": 1800}, {"title": ""}, {"description": None}])
def test_patch_enforces_field_constraints(client: TestClient, db_session: Session, patch: dict) -> None:
    owner = make_user(db_session)
    listing = make_listing(db_session, owner)

    res = client.patch(f"/api/listings/{listing.id}", json=patch, headers=auth_headers(owner))

    assert res.status_code == 422

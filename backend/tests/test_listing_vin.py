"""A vehicle can have only one active listing (unique VIN among active listings)."""

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from tests.factories import auth_headers, listing_payload, make_listing, make_user

VIN = "WVWZZZ1KZAW000001"


def test_second_active_listing_for_the_same_vin_is_a_conflict(client: TestClient, db_session: Session) -> None:
    make_listing(db_session, make_user(db_session), vin=VIN)
    seller = make_user(db_session)

    res = client.post("/api/listings", json=listing_payload(vin=VIN.lower()), headers=auth_headers(seller))

    assert res.status_code == 409


def test_vehicle_can_be_listed_again_after_the_listing_is_closed(client: TestClient, db_session: Session) -> None:
    make_listing(db_session, make_user(db_session), vin=VIN, status="closed")
    seller = make_user(db_session)

    res = client.post("/api/listings", json=listing_payload(vin=VIN), headers=auth_headers(seller))

    assert res.status_code == 201


def test_reactivating_a_closed_duplicate_is_a_conflict(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    closed = make_listing(db_session, owner, vin=VIN, status="closed")
    make_listing(db_session, make_user(db_session), vin=VIN)

    res = client.patch(f"/api/listings/{closed.id}", json={"status": "active"}, headers=auth_headers(owner))

    assert res.status_code == 409

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.domain.enums import BodyType, Fuel, values
from tests.factories import auth_headers, listing_payload, make_listing, make_user


def test_create_listing_snapshots_contact_from_profile(client: TestClient, db_session: Session) -> None:
    user = make_user(db_session, first_name="Anna", phone="+48600700800")

    res = client.post("/api/listings", json=listing_payload(), headers=auth_headers(user))

    assert res.status_code == 201
    body = res.json()
    assert body["owner_id"] == user.id
    assert body["contact_first_name"] == "Anna"
    assert body["contact_phone"] == "+48600700800"


def test_create_listing_requires_authentication(client: TestClient) -> None:
    res = client.post("/api/listings", json=listing_payload())

    assert res.status_code == 401


def test_only_owner_can_update_listing(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    other = make_user(db_session)
    listing = make_listing(db_session, owner)

    forbidden = client.patch(f"/api/listings/{listing.id}", json={"price": "1"}, headers=auth_headers(other))
    allowed = client.patch(f"/api/listings/{listing.id}", json={"price": "35000"}, headers=auth_headers(owner))

    assert forbidden.status_code == 403
    assert allowed.status_code == 200
    assert float(allowed.json()["price"]) == 35000


def test_only_owner_can_delete_listing(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    other = make_user(db_session)
    listing = make_listing(db_session, owner)

    assert client.delete(f"/api/listings/{listing.id}", headers=auth_headers(other)).status_code == 403
    assert client.delete(f"/api/listings/{listing.id}", headers=auth_headers(owner)).status_code == 204
    assert client.get(f"/api/listings/{listing.id}").status_code == 404


def test_list_filters_and_sorts_active_listings(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    make_listing(db_session, owner, title="Cheap diesel", fuel="diesel", price=20_000)
    make_listing(db_session, owner, title="Mid diesel", fuel="diesel", price=30_000)
    make_listing(db_session, owner, title="Pricey diesel", fuel="diesel", price=90_000)
    make_listing(db_session, owner, title="Petrol", fuel="petrol", price=25_000)
    make_listing(db_session, owner, title="Closed diesel", fuel="diesel", price=21_000, status="closed")

    res = client.get("/api/listings", params={"fuel": "diesel", "price_max": 50_000, "sort": "price_asc"})

    assert res.status_code == 200
    body = res.json()
    assert [item["title"] for item in body["items"]] == ["Cheap diesel", "Mid diesel"]
    assert body["total"] == 2


@pytest.mark.parametrize("patch", [{"status": "deleted"}, {"body_type": "spaceship"}, {"fuel": "coal"}])
def test_update_rejects_values_outside_the_domain(client: TestClient, db_session: Session, patch: dict) -> None:
    owner = make_user(db_session)
    listing = make_listing(db_session, owner)

    res = client.patch(f"/api/listings/{listing.id}", json=patch, headers=auth_headers(owner))

    assert res.status_code == 422


def test_catalog_options_come_from_domain_enums(client: TestClient) -> None:
    options = client.get("/api/catalog/options").json()

    assert [item["value"] for item in options["body_types"]] == values(BodyType)
    assert [item["value"] for item in options["fuels"]] == values(Fuel)

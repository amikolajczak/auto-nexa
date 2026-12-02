from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.orm import Session

from tests.factories import make_listing, make_user


@pytest.fixture
def cars(db_session: Session) -> None:
    owner = make_user(db_session)
    make_listing(db_session, owner, title="Audi A4 Avant", make="Audi", model="A4", generation=None, city="Warszawa")
    make_listing(db_session, owner, title="Audi A6", make="Audi", model="A6", generation=None, city="Kraków")
    make_listing(db_session, owner, title="100% bezwypadkowy Seat", make="Seat", model="Leon", city="Wrocław")


def _titles(client: TestClient, **params: Any) -> list[str]:
    res = client.get("/api/listings", params={"sort": "price_asc", **params})
    assert res.status_code == 200
    return sorted(item["title"] for item in res.json()["items"])


@pytest.mark.usefixtures("cars")
def test_catalog_fields_match_exactly_ignoring_case(client: TestClient) -> None:
    assert _titles(client, make="audi", model="a4") == ["Audi A4 Avant"]
    assert _titles(client, make="audi", model="A") == []  # no longer a substring match


@pytest.mark.usefixtures("cars")
def test_free_text_fields_match_substrings(client: TestClient) -> None:
    assert _titles(client, city="warsz") == ["Audi A4 Avant"]
    assert _titles(client, title="avant") == ["Audi A4 Avant"]


@pytest.mark.usefixtures("cars")
def test_like_wildcards_typed_by_users_are_literal(client: TestClient) -> None:
    assert _titles(client, title="100%") == ["100% bezwypadkowy Seat"]
    assert _titles(client, title="%") == ["100% bezwypadkowy Seat"]  # previously matched everything
    assert _titles(client, city="W_rszawa") == []


@pytest.mark.parametrize(
    ("where", "index"),
    [
        ("lower(make) = 'audi' AND lower(model) = 'a4'", "ix_listings_make_model"),
        ("city ILIKE '%warsz%'", "ix_listings_city_trgm"),
        ("title ILIKE '%avant%'", "ix_listings_title_trgm"),
    ],
)
@pytest.mark.usefixtures("cars")
def test_filters_can_use_their_indexes(db_session: Session, where: str, index: str) -> None:
    db_session.execute(text("SET LOCAL enable_seqscan = off"))

    plan = "\n".join(db_session.execute(text(f"EXPLAIN SELECT id FROM listings WHERE {where}")).scalars())

    assert index in plan


def test_equipment_filter_requires_every_item(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    make_listing(db_session, owner, title="Full", equipment=["abs", "bluetooth"])
    make_listing(db_session, owner, title="Basic", equipment=["abs"])

    assert _titles(client, equipment=["abs", "bluetooth"]) == ["Full"]
    assert _titles(client, equipment=["abs"]) == ["Basic", "Full"]


def test_filter_values_outside_the_domain_are_rejected(client: TestClient) -> None:
    assert client.get("/api/listings", params={"fuel": "coal"}).status_code == 422


def test_openapi_documents_each_filter_as_a_query_parameter(client: TestClient) -> None:
    operation = client.get("/openapi.json").json()["paths"]["/api/listings"]["get"]
    names = {parameter["name"] for parameter in operation["parameters"]}

    assert {"make", "year_min", "price_max", "equipment", "page", "page_size", "sort"} <= names

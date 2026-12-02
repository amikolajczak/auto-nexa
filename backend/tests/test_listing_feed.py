from datetime import datetime

from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session

from app.models.listing import Listing
from app.services.listings import _base_query, parse_sort
from tests.factories import auth_headers, make_listing, make_user


def test_default_feed_query_is_served_by_the_partial_index(db_session: Session) -> None:
    owner = make_user(db_session)
    for i in range(3):
        make_listing(db_session, owner, title=f"Car {i}")
    # Few rows make a sequential scan cheaper; disable it to prove the index matches the query.
    db_session.execute(text("SET LOCAL enable_seqscan = off"))
    query = _base_query().with_only_columns(Listing.id).order_by(*parse_sort(None)).limit(20)
    compiled = query.compile(dialect=postgresql.dialect(), compile_kwargs={"literal_binds": True})

    plan = "\n".join(db_session.execute(text(f"EXPLAIN {compiled}")).scalars())

    assert "ix_listings_active_feed" in plan
    assert "Sort" not in plan  # rows come out of the index already ordered


def test_updated_at_moves_on_edit(client: TestClient, db_session: Session) -> None:
    owner = make_user(db_session)
    listing = make_listing(db_session, owner)
    created, before = listing.created_at, listing.updated_at

    res = client.patch(f"/api/listings/{listing.id}", json={"price": "35000"}, headers=auth_headers(owner))

    assert res.status_code == 200
    assert datetime.fromisoformat(res.json()["updated_at"]) > before
    assert datetime.fromisoformat(res.json()["created_at"]) == created

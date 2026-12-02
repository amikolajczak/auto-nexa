"""Minimal test data builders. Defaults describe a valid object; tests override what they assert on."""

from datetime import date
from decimal import Decimal
from itertools import count
from typing import Any

from sqlalchemy.orm import Session

from app.core.security import create_access_token, hash_password
from app.models.listing import Listing
from app.models.user import User

_seq = count(1)


def make_user(db: Session, **overrides: Any) -> User:
    n = next(_seq)
    fields: dict[str, Any] = {
        "email": f"user{n}@example.com",
        "password_hash": hash_password("password123"),
        "first_name": "Jan",
        "last_name": "Kowalski",
        "phone": "+48500100200",
        "email_verified": True,
    }
    fields.update(overrides)
    user = User(**fields)
    db.add(user)
    db.flush()
    return user


def listing_payload(**overrides: Any) -> dict[str, Any]:
    """Valid body for POST /api/listings."""
    payload: dict[str, Any] = {
        "title": "Seat Leon 2015",
        "make": "Seat",
        "model": "Leon",
        "generation": "III (2012-2020)",
        "year": 2015,
        "mileage": 150_000,
        "fuel": "diesel",
        "engine_capacity_cc": 1968,
        "engine_power_hp": 150,
        "transmission": "manual",
        "drivetrain": "fwd",
        "body_type": "hatchback",
        "price": "39000",
        "vin": "VSSZZZ5FZFR000001",
        "plate_number": "WA12345",
        "first_registration_date": "2015-03-01",
        "first_registration_country": "Polska",
        "current_registration_country": "Polska",
        "vehicle_condition": "used",
        "damage_status": "undamaged",
        "steering": "lhd",
        "seller_type": "private",
        "offer_type": "sale",
        "city": "Warszawa",
        "voivodeship": "mazowieckie",
        "description": "Garażowany, serwisowany w ASO.",
    }
    payload.update(overrides)
    return payload


def make_listing(db: Session, owner: User, **overrides: Any) -> Listing:
    fields = listing_payload()
    fields["price"] = Decimal(fields["price"])
    fields["first_registration_date"] = date.fromisoformat(fields["first_registration_date"])
    # Snapshotted from the owner's profile, as the API does on create.
    fields["contact_first_name"] = owner.first_name
    fields["contact_phone"] = owner.phone
    # Each listing is a different vehicle unless a test says otherwise (one active listing per VIN).
    fields["vin"] = f"TESTVIN{next(_seq):010d}"
    fields.update(overrides)
    listing = Listing(owner_id=owner.id, **fields)
    db.add(listing)
    db.flush()
    return listing


def auth_headers(user: User) -> dict[str, str]:
    return {"Authorization": f"Bearer {create_access_token(str(user.id))}"}

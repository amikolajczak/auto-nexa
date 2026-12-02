"""The database enforces listing integrity on its own, and stays in sync with the domain enums."""

import re
from enum import StrEnum
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.domain import enums
from tests.factories import make_listing, make_user

COLUMN_ENUMS: dict[str, type[StrEnum]] = {
    "fuel": enums.Fuel,
    "transmission": enums.Transmission,
    "drivetrain": enums.Drivetrain,
    "body_type": enums.BodyType,
    "vehicle_condition": enums.VehicleCondition,
    "damage_status": enums.DamageStatus,
    "steering": enums.Steering,
    "seller_type": enums.SellerType,
    "offer_type": enums.OfferType,
    "status": enums.ListingStatus,
}


@pytest.mark.parametrize(("column", "enum"), COLUMN_ENUMS.items())
def test_check_constraint_allows_exactly_the_enum_values(db_session: Session, column: str, enum: type[StrEnum]) -> None:
    definition = db_session.execute(
        text("SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conname = :name"),
        {"name": f"ck_listings_{column}_valid"},
    ).scalar_one()

    allowed = set(re.findall(r"'([^']+)'::", definition))

    assert allowed == {member.value for member in enum}, f"migrate {column} after changing {enum.__name__}"


@pytest.mark.parametrize(
    "overrides",
    [
        {"fuel": "coal"},
        {"status": "deleted"},
        {"price": 0},
        {"fuel": "electric", "engine_capacity_cc": 1600},
        {"fuel": "diesel", "engine_capacity_cc": None},
        {"vehicle_condition": "used", "first_registration_date": None},
        {"city": "  "},
    ],
)
def test_database_rejects_invalid_rows_written_around_the_api(db_session: Session, overrides: dict[str, Any]) -> None:
    owner = make_user(db_session)

    with pytest.raises(IntegrityError):
        make_listing(db_session, owner, **overrides)


def test_new_electric_car_without_registration_is_valid(db_session: Session) -> None:
    owner = make_user(db_session)

    listing = make_listing(
        db_session,
        owner,
        fuel="electric",
        engine_capacity_cc=None,
        vehicle_condition="new",
        plate_number=None,
        first_registration_date=None,
        first_registration_country=None,
        current_registration_country=None,
    )

    assert listing.id is not None

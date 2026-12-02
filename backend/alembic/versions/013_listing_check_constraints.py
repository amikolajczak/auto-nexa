"""listings: CHECK constraints for closed value sets, ranges and cross-field rules (ADR 0008)

Value lists are written out here rather than imported from app.domain.enums: a migration is a
frozen record of the schema at one point in time. tests/test_db_constraints.py fails when the
enums and these constraints drift apart.

Existing rows that violate a rule make the upgrade fail; that is intended, because the
alternative is inventing values.

Revision ID: 013
Revises: 012
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "013"
down_revision: str | None = "012"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

VALUE_SETS = {
    "fuel": ("petrol", "diesel", "hybrid", "electric", "lpg", "cng"),
    "transmission": ("manual", "automatic"),
    "drivetrain": ("fwd", "rwd", "awd"),
    "body_type": ("sedan", "hatchback", "kombi", "suv", "van", "coupe", "cabriolet", "pickup", "minivan"),
    "vehicle_condition": ("new", "used"),
    "damage_status": ("undamaged", "damaged"),
    "steering": ("lhd", "rhd"),
    "seller_type": ("private", "company"),
    "offer_type": ("sale", "leasing"),
    "status": ("active", "closed"),
}

RULES = {
    "price_positive": "price > 0",
    "year_range": "year BETWEEN 1950 AND 2100",
    "mileage_non_negative": "mileage >= 0",
    "engine_power_range": "engine_power_hp BETWEEN 1 AND 2000",
    "engine_capacity_range": "engine_capacity_cc IS NULL OR engine_capacity_cc BETWEEN 50 AND 20000",
    "seats_range": "seats IS NULL OR seats BETWEEN 1 AND 20",
    "doors_range": "doors IS NULL OR doors BETWEEN 1 AND 10",
    "vin_length": "char_length(vin) BETWEEN 5 AND 32",
    "title_not_blank": "char_length(btrim(title)) >= 3",
    "location_not_blank": "btrim(city) <> '' AND btrim(voivodeship) <> ''",
    # NULL capacity means "electric", not "unknown"
    "capacity_iff_combustion": "(fuel = 'electric') = (engine_capacity_cc IS NULL)",
    "used_vehicle_registered": (
        "vehicle_condition = 'new' OR (first_registration_date IS NOT NULL "
        "AND first_registration_country IS NOT NULL AND current_registration_country IS NOT NULL)"
    ),
}


def _constraints() -> dict[str, str]:
    in_sets = {
        f"{column}_valid": f"{column} IN ({', '.join(repr(value) for value in values)})"
        for column, values in VALUE_SETS.items()
    }
    return {**in_sets, **RULES}


def upgrade() -> None:
    for name, condition in _constraints().items():
        op.create_check_constraint(f"ck_listings_{name}", "listings", condition)


def downgrade() -> None:
    for name in _constraints():
        op.drop_constraint(f"ck_listings_{name}", "listings", type_="check")

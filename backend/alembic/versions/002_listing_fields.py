"""expand listing fields for sell form

Revision ID: 002
Revises: 001
Create Date: 2026-04-16
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("listings", sa.Column("generation", sa.String(120), nullable=False, server_default=""))
    op.add_column("listings", sa.Column("engine_capacity_cc", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("listings", sa.Column("engine_power_hp", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("listings", sa.Column("transmission", sa.String(40), nullable=False, server_default="manual"))
    op.add_column("listings", sa.Column("drivetrain", sa.String(40), nullable=False, server_default="fwd"))
    op.add_column("listings", sa.Column("body_type", sa.String(40), nullable=False, server_default="hatchback"))
    op.add_column("listings", sa.Column("plate_number", sa.String(32), nullable=False, server_default=""))
    op.add_column(
        "listings",
        sa.Column("first_registration_date", sa.Date(), nullable=False, server_default="2000-01-01"),
    )
    op.add_column(
        "listings",
        sa.Column("first_registration_country", sa.String(80), nullable=False, server_default="Polska"),
    )
    op.add_column(
        "listings",
        sa.Column("current_registration_country", sa.String(80), nullable=False, server_default="Polska"),
    )
    op.add_column(
        "listings",
        sa.Column("vehicle_condition", sa.String(20), nullable=False, server_default="used"),
    )
    op.add_column(
        "listings",
        sa.Column("damage_status", sa.String(20), nullable=False, server_default="undamaged"),
    )
    op.add_column("listings", sa.Column("steering", sa.String(10), nullable=False, server_default="lhd"))
    op.add_column("listings", sa.Column("seller_type", sa.String(20), nullable=False, server_default="private"))
    op.add_column("listings", sa.Column("offer_type", sa.String(20), nullable=False, server_default="sale"))
    op.add_column("listings", sa.Column("city", sa.String(120), nullable=False, server_default=""))
    op.add_column("listings", sa.Column("voivodeship", sa.String(80), nullable=False, server_default=""))
    op.add_column("listings", sa.Column("color", sa.String(60), nullable=True))
    op.add_column("listings", sa.Column("seats", sa.Integer(), nullable=True))
    op.add_column("listings", sa.Column("doors", sa.Integer(), nullable=True))
    op.add_column(
        "listings",
        sa.Column("equipment", postgresql.JSONB(astext_type=sa.Text()), nullable=False, server_default="[]"),
    )

    op.execute("UPDATE listings SET vin = 'UNKNOWN' WHERE vin IS NULL OR vin = ''")
    op.alter_column("listings", "vin", existing_type=sa.String(32), nullable=False, server_default="")

    # Backfill sensible defaults for demo rows already seeded
    op.execute(
        """
        UPDATE listings SET
          generation = CASE
            WHEN make ILIKE 'Seat' AND model ILIKE 'Altea' THEN 'I (2004-2015)'
            WHEN make ILIKE 'Toyota' AND model ILIKE 'Corolla' THEN 'E210 (2018-)'
            WHEN make ILIKE 'Toyota' AND model ILIKE 'Yaris' THEN 'XP210 (2020-)'
            WHEN make ILIKE 'BMW' AND model ILIKE '320d' THEN 'G20 (2018-)'
            WHEN make ILIKE 'BMW' AND model ILIKE 'X1' THEN 'F48 (2015-2022)'
            WHEN make ILIKE 'Volkswagen' AND model ILIKE 'Golf' THEN 'VIII (2019-)'
            WHEN make ILIKE 'Audi' AND model ILIKE 'A4' THEN 'B9 (2015-2023)'
            WHEN make ILIKE 'Skoda' AND model ILIKE 'Octavia' THEN 'IV (2019-)'
            WHEN make ILIKE 'Opel' AND model ILIKE 'Astra' THEN 'K (2015-2021)'
            WHEN make ILIKE 'Ford' AND model ILIKE 'Focus' THEN 'III (2010-2018)'
            ELSE '—'
          END,
          engine_capacity_cc = CASE WHEN fuel = 'diesel' THEN 1968 WHEN fuel = 'hybrid' THEN 1800 ELSE 1498 END,
          engine_power_hp = CASE WHEN fuel = 'diesel' THEN 150 WHEN fuel = 'hybrid' THEN 122 ELSE 130 END,
          transmission = 'manual',
          drivetrain = CASE WHEN model ILIKE 'X1' THEN 'awd' ELSE 'fwd' END,
          body_type = CASE
            WHEN model ILIKE 'X1' OR model ILIKE 'Altea' THEN 'suv'
            WHEN title ILIKE '%Avant%' OR model ILIKE 'Octavia' THEN 'kombi'
            ELSE 'hatchback'
          END,
          plate_number = 'WX ' || LPAD(id::text, 5, '0'),
          first_registration_date = MAKE_DATE(year, 6, 15),
          city = CASE (id % 5)
            WHEN 0 THEN 'Warszawa'
            WHEN 1 THEN 'Kraków'
            WHEN 2 THEN 'Poznań'
            WHEN 3 THEN 'Gdańsk'
            ELSE 'Wrocław'
          END,
          voivodeship = CASE (id % 5)
            WHEN 0 THEN 'mazowieckie'
            WHEN 1 THEN 'małopolskie'
            WHEN 2 THEN 'wielkopolskie'
            WHEN 3 THEN 'pomorskie'
            ELSE 'dolnośląskie'
          END,
          equipment = '["abs","air_conditioning","bluetooth"]'::jsonb
        WHERE generation = '' OR city = ''
        """
    )


def downgrade() -> None:
    op.alter_column("listings", "vin", existing_type=sa.String(32), nullable=True)
    for col in (
        "equipment",
        "doors",
        "seats",
        "color",
        "voivodeship",
        "city",
        "offer_type",
        "seller_type",
        "steering",
        "damage_status",
        "vehicle_condition",
        "current_registration_country",
        "first_registration_country",
        "first_registration_date",
        "plate_number",
        "body_type",
        "drivetrain",
        "transmission",
        "engine_power_hp",
        "engine_capacity_cc",
        "generation",
    ):
        op.drop_column("listings", col)

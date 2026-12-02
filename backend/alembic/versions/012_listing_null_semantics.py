"""listings: NULL for genuinely absent values, no invented defaults

Migration 002 added columns with server defaults so existing rows could be backfilled
('', 0, 'hatchback', '2000-01-01', 'Polska', ...). Those defaults stayed and would silently
invent facts for any insert that omitted a field. Now:

- Fields a vehicle may legitimately lack become nullable:
  generation (not every model has catalogued generations), engine_capacity_cc (electric
  cars have no displacement), plate_number and the first-registration fields (new or
  not-yet-registered cars).
- Known placeholder values in those columns are converted to NULL.
- Every invented default is dropped. Kept: status 'active', equipment '[]', created_at now(),
  which are true for every new row.
- created_at becomes NOT NULL.

Revision ID: 012
Revises: 011
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "012"
down_revision: str | None = "011"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

NULLABLE = {
    "generation": "''",
    "engine_capacity_cc": "0",
    "plate_number": "''",
    "first_registration_date": "DATE '2000-01-01'",
    "first_registration_country": "''",
    "current_registration_country": "''",
}

# Column -> default restored on downgrade.
DROPPED_DEFAULTS = {
    "vin": "''",
    "description": "''",
    "generation": "''",
    "engine_capacity_cc": "0",
    "engine_power_hp": "0",
    "transmission": "'manual'",
    "drivetrain": "'fwd'",
    "body_type": "'hatchback'",
    "plate_number": "''",
    "first_registration_date": "'2000-01-01'",
    "first_registration_country": "'Polska'",
    "current_registration_country": "'Polska'",
    "vehicle_condition": "'used'",
    "damage_status": "'undamaged'",
    "steering": "'lhd'",
    "seller_type": "'private'",
    "offer_type": "'sale'",
    "city": "''",
    "voivodeship": "''",
    "contact_first_name": "''",
    "contact_phone": "''",
}


def upgrade() -> None:
    for column in DROPPED_DEFAULTS:
        op.alter_column("listings", column, server_default=None)
    for column, placeholder in NULLABLE.items():
        op.alter_column("listings", column, nullable=True)
        op.execute(f"UPDATE listings SET {column} = NULL WHERE {column} = {placeholder}")
    op.alter_column("listings", "created_at", nullable=False)


def downgrade() -> None:
    op.alter_column("listings", "created_at", nullable=True)
    for column, placeholder in NULLABLE.items():
        op.execute(f"UPDATE listings SET {column} = {placeholder} WHERE {column} IS NULL")
        op.alter_column("listings", column, nullable=False)
    for column, default in DROPPED_DEFAULTS.items():
        op.alter_column("listings", column, server_default=sa.text(default))

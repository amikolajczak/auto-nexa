"""one active listing per vehicle: unique VIN among active listings

A car may be listed again after its listing is closed, so closed listings keep their VIN and
history. upper() makes the rule hold for writers that skip the API's normalisation.
Duplicate active VINs in existing data make this migration fail on purpose.

Revision ID: 016
Revises: 015
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "016"
down_revision: str | None = "015"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE UNIQUE INDEX uq_listings_active_vin ON listings (upper(vin)) WHERE status = 'active'")


def downgrade() -> None:
    op.drop_index("uq_listings_active_vin", table_name="listings")

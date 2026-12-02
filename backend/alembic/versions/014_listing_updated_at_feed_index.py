"""listings.updated_at and a partial index for the public feed

The default listing query is
    WHERE status = 'active' ORDER BY created_at DESC, id DESC LIMIT n OFFSET m
A partial index on exactly that ordering serves it without a sort and leaves closed
listings out of the index.

Revision ID: 014
Revises: 013
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "014"
down_revision: str | None = "013"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "listings",
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.execute("UPDATE listings SET updated_at = created_at")
    op.execute(
        "CREATE INDEX ix_listings_active_feed ON listings (created_at DESC, id DESC) WHERE status = 'active'"
    )


def downgrade() -> None:
    op.drop_index("ix_listings_active_feed", table_name="listings")
    op.drop_column("listings", "updated_at")

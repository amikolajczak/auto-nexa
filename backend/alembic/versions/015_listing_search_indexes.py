"""listings: indexes that match the search filters

- make/model come from catalog dropdowns and are matched exactly, case-insensitively:
  lower(make) = lower(:make). One composite expression index replaces the plain B-tree
  indexes on make and model, which ILIKE could not use.
- title and city are free text matched by substring: trigram GIN indexes (pg_trgm) serve
  ILIKE '%...%'.

Revision ID: 015
Revises: 014
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "015"
down_revision: str | None = "014"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.drop_index("ix_listings_make", table_name="listings")
    op.drop_index("ix_listings_model", table_name="listings")
    op.execute("CREATE INDEX ix_listings_make_model ON listings (lower(make), lower(model))")
    op.execute("CREATE INDEX ix_listings_title_trgm ON listings USING gin (title gin_trgm_ops)")
    op.execute("CREATE INDEX ix_listings_city_trgm ON listings USING gin (city gin_trgm_ops)")


def downgrade() -> None:
    op.drop_index("ix_listings_city_trgm", table_name="listings")
    op.drop_index("ix_listings_title_trgm", table_name="listings")
    op.drop_index("ix_listings_make_model", table_name="listings")
    op.create_index("ix_listings_model", "listings", ["model"])
    op.create_index("ix_listings_make", "listings", ["make"])

"""knowledge documents carry a language (pl | en)

Existing rows were indexed from the Polish-only knowledge base, hence the 'pl' backfill.
Paths become language-qualified (pl/terms.md) on the next reindex.

Revision ID: 007
Revises: 006
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "007"
down_revision: str | None = "006"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column("documents", sa.Column("language", sa.String(2), nullable=False, server_default="pl"))
    op.create_check_constraint("ck_documents_language", "documents", "language IN ('pl', 'en')")
    op.create_index("ix_documents_language", "documents", ["language"])


def downgrade() -> None:
    op.drop_index("ix_documents_language", table_name="documents")
    op.drop_constraint("ck_documents_language", "documents", type_="check")
    op.drop_column("documents", "language")

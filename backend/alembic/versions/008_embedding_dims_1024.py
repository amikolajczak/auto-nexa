"""resize chunk embeddings to 1024 dims for intfloat/multilingual-e5-large (ADR 0006)

Vectors of different dimensions cannot be converted, so existing chunks are deleted.
They are derived data: the knowledge base is reindexed on startup (scripts/seed.py) or via
POST /api/admin/reindex.

Revision ID: 008
Revises: 007
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "008"
down_revision: str | None = "007"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def _resize(dims: int) -> None:
    op.execute("DELETE FROM document_chunks")
    op.execute("DELETE FROM documents")
    op.execute(f"ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector({dims})")


def upgrade() -> None:
    _resize(1024)


def downgrade() -> None:
    _resize(1536)

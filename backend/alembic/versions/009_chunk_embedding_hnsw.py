"""HNSW index for cosine-distance search on chunk embeddings

Default build parameters (m=16, ef_construction=64) are ample for this corpus; they are the
knobs to revisit, together with hnsw.ef_search, when the corpus grows by orders of magnitude.

Revision ID: 009
Revises: 008
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from alembic import op

revision: str = "009"
down_revision: str | None = "008"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE INDEX ix_document_chunks_embedding_hnsw ON document_chunks USING hnsw (embedding vector_cosine_ops)"
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunks_embedding_hnsw", table_name="document_chunks")

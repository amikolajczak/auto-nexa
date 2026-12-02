"""full-text search on knowledge chunks

- document_chunks.language: denormalised from documents. A generated column cannot read
  another table, and the text-search configuration depends on the language; it also lets
  vector search filter without a join.
- search_vector: generated tsvector. English uses the built-in 'english' configuration
  (stemming); PostgreSQL ships no Polish configuration, so Polish uses 'simple' with unaccent
  (no inflection handling; embeddings cover that).
- unaccent() is only STABLE, so an IMMUTABLE wrapper is required inside a generated column.

Revision ID: 010
Revises: 009
Create Date: 2026-12-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "010"
down_revision: str | None = "009"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SEARCH_VECTOR = """
CASE WHEN language = 'en'
     THEN to_tsvector('english'::regconfig, coalesce(heading, '') || ' ' || content)
     ELSE to_tsvector('simple'::regconfig, immutable_unaccent(coalesce(heading, '') || ' ' || content))
END
"""


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")
    op.execute(
        """
        CREATE FUNCTION immutable_unaccent(text) RETURNS text
        LANGUAGE sql IMMUTABLE PARALLEL SAFE STRICT
        AS $$ SELECT public.unaccent('public.unaccent'::regdictionary, $1) $$
        """
    )
    op.add_column("document_chunks", sa.Column("language", sa.String(2), nullable=False, server_default="pl"))
    op.execute("UPDATE document_chunks c SET language = d.language FROM documents d WHERE d.id = c.document_id")
    op.alter_column("document_chunks", "language", server_default=None)
    op.create_check_constraint("ck_document_chunks_language", "document_chunks", "language IN ('pl', 'en')")
    op.create_index("ix_document_chunks_language", "document_chunks", ["language"])
    op.execute(f"ALTER TABLE document_chunks ADD COLUMN search_vector tsvector GENERATED ALWAYS AS ({SEARCH_VECTOR}) STORED")
    op.create_index(
        "ix_document_chunks_search_vector", "document_chunks", ["search_vector"], postgresql_using="gin"
    )


def downgrade() -> None:
    op.drop_index("ix_document_chunks_search_vector", table_name="document_chunks")
    op.drop_column("document_chunks", "search_vector")
    op.drop_index("ix_document_chunks_language", table_name="document_chunks")
    op.drop_constraint("ck_document_chunks_language", "document_chunks", type_="check")
    op.drop_column("document_chunks", "language")
    op.execute("DROP FUNCTION immutable_unaccent(text)")

import pytest
from sqlalchemy.orm import Session

from app.rag.embeddings import embedding_dims
from app.rag.schema_check import EmbeddingDimensionMismatch, ensure_embedding_dims_match, vector_column_dims


def test_migrated_column_matches_the_default_provider_dimension(db_session: Session) -> None:
    connection = db_session.connection()

    assert vector_column_dims(connection) == embedding_dims() == 1024
    ensure_embedding_dims_match(connection)


def test_mismatch_stops_startup_with_an_actionable_message(db_session: Session) -> None:
    with pytest.raises(EmbeddingDimensionMismatch, match=r"vector\(1024\).*384"):
        ensure_embedding_dims_match(db_session.connection(), provider_dims=384)

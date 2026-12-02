"""Fail fast when the vector column and the embedding provider disagree.

The column dimension is set by migrations; the vector dimension follows from the configured
model. A mismatch would otherwise surface only when the first chunk is written or queried.
"""

from sqlalchemy import Connection, text

from app.rag.embeddings import describe_embeddings, embedding_dims


class EmbeddingDimensionMismatch(RuntimeError):
    pass


def vector_column_dims(connection: Connection) -> int:
    # For pgvector columns, atttypmod holds the declared dimension.
    return int(
        connection.execute(
            text(
                "SELECT atttypmod FROM pg_attribute "
                "WHERE attrelid = 'document_chunks'::regclass AND attname = 'embedding'"
            )
        ).scalar_one()
    )


def ensure_embedding_dims_match(connection: Connection, provider_dims: int | None = None) -> None:
    column = vector_column_dims(connection)
    provider = embedding_dims() if provider_dims is None else provider_dims
    if column != provider:
        raise EmbeddingDimensionMismatch(
            f"document_chunks.embedding is vector({column}) but the embedding provider "
            f"{describe_embeddings()} produces {provider} dimensions. Change the model back, "
            "or add a migration that resizes the column (see ADR 0006)."
        )

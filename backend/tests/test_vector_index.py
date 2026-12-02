from pathlib import Path

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.rag.embeddings import embed_query
from app.rag.ingest import reindex_knowledge
from app.rag.retrieve import retrieve_chunks

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


def test_hnsw_index_exists_with_cosine_ops(db_session: Session) -> None:
    definition = db_session.execute(
        text("SELECT indexdef FROM pg_indexes WHERE indexname = 'ix_document_chunks_embedding_hnsw'")
    ).scalar_one()

    assert "USING hnsw" in definition
    assert "vector_cosine_ops" in definition


def test_nearest_neighbour_query_can_use_the_index(db_session: Session) -> None:
    reindex_knowledge(db_session, knowledge_dir=str(KNOWLEDGE_DIR))
    # The corpus is tiny, so the planner rightly prefers a sequential scan; disable it to
    # prove the index matches the query shape (operator class and ORDER BY expression).
    db_session.execute(text("SET LOCAL enable_seqscan = off"))
    vector = str(embed_query("edit a listing"))

    plan = "\n".join(
        db_session.execute(
            text("EXPLAIN SELECT id FROM document_chunks ORDER BY embedding <=> CAST(:v AS vector) LIMIT 4"),
            {"v": vector},
        ).scalars()
    )

    assert "ix_document_chunks_embedding_hnsw" in plan


def test_language_filtered_query_returns_exact_top_k(db_session: Session) -> None:
    # At this corpus size the planner serves the language filter from ix_documents_language
    # and sorts, so this checks the result contract, not the HNSW iterative scan.
    reindex_knowledge(db_session, knowledge_dir=str(KNOWLEDGE_DIR))

    rows = retrieve_chunks(db_session, "How long do I have to edit a listing?", language="en", top_k=10)

    assert len(rows) == 10
    assert {chunk.document.language for chunk, _ in rows} == {"en"}
    distances = [distance for _, distance in rows]
    assert distances == sorted(distances)

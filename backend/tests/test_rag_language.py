from pathlib import Path

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document
from app.rag.ingest import reindex_knowledge
from app.rag.retrieve import retrieve_chunks

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


def test_reindex_tags_documents_with_language_and_title(db_session: Session) -> None:
    reindex_knowledge(db_session, knowledge_dir=str(KNOWLEDGE_DIR))

    rows = db_session.execute(select(Document.language, func.count().label("n")).group_by(Document.language)).all()
    counts: dict[str, int] = {row.language: row.n for row in rows}
    terms_en = db_session.scalars(select(Document).where(Document.path == "en/terms.md")).one()

    assert counts["pl"] == counts["en"] > 0
    assert terms_en.language == "en"
    assert terms_en.title == "Auto Copilot terms of service"


def test_retrieval_only_returns_chunks_in_requested_language(db_session: Session) -> None:
    reindex_knowledge(db_session, knowledge_dir=str(KNOWLEDGE_DIR))

    for language in ("pl", "en"):
        for mode in ("hybrid", "vector", "fulltext"):
            rows = retrieve_chunks(db_session, "How long can I edit a listing?", language=language, top_k=10, mode=mode)

            assert rows, mode
            assert {row.chunk.document.language for row in rows} == {language}, mode

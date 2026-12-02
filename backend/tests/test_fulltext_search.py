from pathlib import Path

import pytest
from sqlalchemy.orm import Session

from app.rag.ingest import reindex_knowledge
from app.rag.retrieve import fulltext_search

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@pytest.fixture
def indexed(db_session: Session) -> Session:
    reindex_knowledge(db_session, knowledge_dir=str(KNOWLEDGE_DIR))
    return db_session


def _top_heading(db: Session, query: str, language: str) -> str | None:
    rows = fulltext_search(db, query, language=language, top_k=1)  # type: ignore[arg-type]
    return rows[0][0].heading if rows else None


def test_english_matches_inflected_forms(indexed: Session) -> None:
    # "edited" occurs nowhere in the corpus; stemming matches it to "edit"/"editing"
    rows = fulltext_search(indexed, "edited", language="en", top_k=3)

    assert rows
    assert all("edit" in f"{chunk.heading} {chunk.content}".lower() for chunk, _ in rows)
    assert all("edited" not in f"{chunk.heading} {chunk.content}".lower() for chunk, _ in rows)


def test_polish_matches_without_diacritics(indexed: Session) -> None:
    assert _top_heading(indexed, "ile zdjec moge dodac", "pl") == "Ile zdjęć mogę dodać?"


def test_natural_question_matches_any_term(indexed: Session) -> None:
    rows = fulltext_search(indexed, "Is a VIN required before I publish?", language="en", top_k=5)

    assert rows
    assert all("VIN" in chunk.content or "vin" in chunk.content.lower() for chunk, _ in rows[:1])


def test_results_stay_in_the_requested_language(indexed: Session) -> None:
    rows = fulltext_search(indexed, "VIN", language="pl", top_k=10)

    assert rows
    assert {chunk.language for chunk, _ in rows} == {"pl"}


def test_query_of_only_stopwords_returns_nothing(indexed: Session) -> None:
    assert fulltext_search(indexed, "the and of", language="en", top_k=5) == []

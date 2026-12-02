"""Copilot behaviour across UI and question languages (ADR 0005), offline mode, real Postgres."""

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.graphs.copilot_graph import run_copilot
from app.graphs.i18n_msgs import msg
from app.graphs.state import CopilotState
from app.models.document import Document
from app.rag.ingest import reindex_knowledge

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    for module in ("app.llm.claude_client", "app.graphs.nodes.route", "app.graphs.nodes.rag_nodes"):
        monkeypatch.setattr(f"{module}.get_anthropic", lambda: None)


@pytest.fixture
def indexed(db_session: Session) -> Session:
    reindex_knowledge(db_session, knowledge_dir=str(KNOWLEDGE_DIR))
    return db_session


def _ask(db: Session, message: str, ui_lang: str) -> CopilotState:
    return run_copilot(db, {"message": message, "lang": ui_lang, "conversation": [], "draft": None})


@pytest.mark.parametrize(
    ("question", "ui_lang", "expected"),
    [
        ("How long do I have to edit a listing?", "pl", "en"),
        ("Ile mam czasu na edycję ogłoszenia?", "en", "pl"),
        ("How long do I have to edit a listing?", "en", "en"),
    ],
)
def test_knowledge_answers_follow_the_question_language(
    indexed: Session, question: str, ui_lang: str, expected: str
) -> None:
    result = _ask(indexed, question, ui_lang)

    assert result["intent"] == "knowledge_rag"
    assert result["answer_language"] == expected
    source_ids = {source.document_id for source in result["sources"]}
    languages = indexed.scalars(select(Document.language).where(Document.id.in_(source_ids))).all()
    assert set(languages) == {expected}


def test_unsupported_language_gets_a_notice_in_the_ui_language(indexed: Session) -> None:
    result = _ask(indexed, "Wie lange kann ich eine Anzeige bearbeiten?", "pl")

    assert result["intent"] == "other"
    assert result["assistant_message"] == msg("pl", "unsupported_language")
    assert result["sources"] == []


@pytest.mark.parametrize(("max_distance", "answers_from_docs"), [(0.0, False), (2.0, True)])
def test_relevance_threshold_decides_between_sources_and_not_found(
    indexed: Session, monkeypatch: pytest.MonkeyPatch, max_distance: float, answers_from_docs: bool
) -> None:
    monkeypatch.setattr(get_settings(), "retrieval_max_distance", max_distance)

    result = _ask(indexed, "How long do I have to edit a listing?", "en")

    assert bool(result["sources"]) is answers_from_docs
    if not answers_from_docs:
        assert result["assistant_message"] == msg("en", "rag_empty")

import shutil
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.document import Document, DocumentChunk
from app.rag import ingest
from app.rag.ingest import reindex_knowledge

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"


@pytest.fixture
def knowledge(tmp_path: Path) -> Path:
    target = tmp_path / "knowledge"
    shutil.copytree(KNOWLEDGE_DIR, target)
    return target


@pytest.fixture
def embedded_texts(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Records every text sent to the embedding provider."""
    seen: list[str] = []
    original = ingest.embed_texts

    def recording(texts: list[str]) -> list[list[float]]:
        seen.extend(texts)
        return original(texts)

    monkeypatch.setattr(ingest, "embed_texts", recording)
    return seen


def _counts(db: Session) -> tuple[int, int]:
    return db.scalar(select(func.count()).select_from(Document)) or 0, db.scalar(
        select(func.count()).select_from(DocumentChunk)
    ) or 0


def test_unchanged_documents_are_not_re_embedded(
    db_session: Session, knowledge: Path, embedded_texts: list[str]
) -> None:
    first = reindex_knowledge(db_session, knowledge_dir=str(knowledge))
    embedded_texts.clear()

    second = reindex_knowledge(db_session, knowledge_dir=str(knowledge))

    assert first["embedded"] == first["documents"] > 0
    assert second == {**second, "embedded": 0, "unchanged": first["documents"], "removed": 0}
    assert embedded_texts == []


def test_only_changed_document_is_re_embedded(db_session: Session, knowledge: Path, embedded_texts: list[str]) -> None:
    reindex_knowledge(db_session, knowledge_dir=str(knowledge))
    terms = knowledge / "en" / "terms.md"
    terms.write_text(terms.read_text(encoding="utf-8") + "\n## Contact\n\nWrite to support.\n", encoding="utf-8")
    embedded_texts.clear()

    result = reindex_knowledge(db_session, knowledge_dir=str(knowledge))

    assert result["embedded"] == 1
    assert embedded_texts and all(text.startswith("Auto Copilot terms of service") for text in embedded_texts)
    headings = db_session.scalars(
        select(DocumentChunk.heading).join(Document).where(Document.path == "en/terms.md")
    ).all()
    assert "Contact" in headings


def test_deleted_file_removes_its_document_and_chunks(db_session: Session, knowledge: Path) -> None:
    reindex_knowledge(db_session, knowledge_dir=str(knowledge))
    (knowledge / "pl" / "terms.md").unlink()

    result = reindex_knowledge(db_session, knowledge_dir=str(knowledge))

    assert result["removed"] == 1
    assert db_session.scalars(select(Document).where(Document.path == "pl/terms.md")).first() is None


def test_failed_embedding_leaves_the_previous_index_intact(
    db_session: Session, knowledge: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reindex_knowledge(db_session, knowledge_dir=str(knowledge))
    before = _counts(db_session)
    for path in (knowledge / "en").glob("*.md"):
        path.write_text(path.read_text(encoding="utf-8") + "\nChanged.\n", encoding="utf-8")

    calls = 0

    def failing_after_first(texts: list[str]) -> list[list[float]]:
        nonlocal calls
        calls += 1
        if calls > 1:
            raise ConnectionError("model download failed")
        return [[0.0] * 1024 for _ in texts]

    monkeypatch.setattr(ingest, "embed_texts", failing_after_first)

    with pytest.raises(ConnectionError):
        reindex_knowledge(db_session, knowledge_dir=str(knowledge))

    assert _counts(db_session) == before

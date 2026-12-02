"""Guards against the Polish and English knowledge bases drifting apart (see ADR 0005).

These checks compare structure, not meaning: a translation can still be wrong, but a
document or section added in one language and forgotten in the other fails CI.
"""

from pathlib import Path

import pytest

from app.rag.languages import KNOWLEDGE_LANGUAGES

KNOWLEDGE_DIR = Path(__file__).resolve().parents[2] / "knowledge"
LEGAL_DOCUMENTS = ("terms.md", "data-policy.md")


def _files(lang: str) -> set[str]:
    return {p.name for p in (KNOWLEDGE_DIR / lang).glob("*.md")}


def _headings(path: Path, level: str) -> list[str]:
    return [line for line in path.read_text(encoding="utf-8").splitlines() if line.startswith(level)]


def test_every_language_has_the_same_documents() -> None:
    reference = _files(KNOWLEDGE_LANGUAGES[0])

    assert reference, "knowledge base is empty"
    for lang in KNOWLEDGE_LANGUAGES[1:]:
        assert _files(lang) == reference, f"{lang}/ differs from {KNOWLEDGE_LANGUAGES[0]}/"


@pytest.mark.parametrize("name", sorted(_files(KNOWLEDGE_LANGUAGES[0])))
def test_translations_have_a_title_and_the_same_sections(name: str) -> None:
    paths = [KNOWLEDGE_DIR / lang / name for lang in KNOWLEDGE_LANGUAGES]

    for path in paths:
        assert len(_headings(path, "# ")) == 1, f"{path} needs exactly one title"
    section_counts = {path.parent.name: len(_headings(path, "## ")) for path in paths}
    assert len(set(section_counts.values())) == 1, f"{name}: section counts differ {section_counts}"


@pytest.mark.parametrize("name", LEGAL_DOCUMENTS)
def test_translated_legal_documents_defer_to_the_polish_version(name: str) -> None:
    text = (KNOWLEDGE_DIR / "en" / name).read_text(encoding="utf-8")

    assert "Polish version prevails" in text

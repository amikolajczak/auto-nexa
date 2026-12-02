import logging

import pytest

from app.graphs.nodes.rag_nodes import validate_citations
from app.graphs.state import CopilotState
from app.schemas.copilot import SourceRef


def _sources(count: int) -> list[SourceRef]:
    return [SourceRef(ref=i, document_id=100 + i, title=f"Doc {i}", excerpt="…") for i in range(1, count + 1)]


def _validate(message: str, sources: list[SourceRef]) -> CopilotState:
    state: CopilotState = {"message": "q", "assistant_message": message, "sources": sources}
    return validate_citations(state)  # type: ignore[return-value]


def test_only_cited_sources_are_returned() -> None:
    result = _validate("You have 30 days [2]. Prices can change [2][4].", _sources(4))

    assert [source.ref for source in result["sources"]] == [2, 4]
    assert result["assistant_message"] == "You have 30 days [2]. Prices can change [2][4]."


def test_fabricated_citation_is_removed_and_logged(caplog: pytest.LogCaptureFixture) -> None:
    with caplog.at_level(logging.WARNING):
        result = _validate("You have 30 days [1]. Also see [7].", _sources(2))

    assert result["assistant_message"] == "You have 30 days [1]. Also see."
    assert [source.ref for source in result["sources"]] == [1]
    assert "fabricated_citations" in caplog.text


def test_answer_without_citations_keeps_all_context_sources() -> None:
    sources = _sources(3)

    result = _validate("You have 30 days.", sources)

    assert result["sources"] == sources
    assert result["assistant_message"] == "You have 30 days."


def test_only_fabricated_citations_fall_back_to_all_sources() -> None:
    result = _validate("See [9].", _sources(2))

    assert result["assistant_message"] == "See."
    assert len(result["sources"]) == 2

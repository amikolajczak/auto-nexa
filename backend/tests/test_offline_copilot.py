"""Regression tests for the offline copilot (no Anthropic key), using the prompts from the README."""

from typing import Any, cast

import pytest
from sqlalchemy.orm import Session

from app.graphs.copilot_graph import run_copilot
from app.graphs.state import CopilotState
from app.schemas.copilot import ConversationMessage, ListingDraft


@pytest.fixture(autouse=True)
def offline(monkeypatch: pytest.MonkeyPatch) -> None:
    """Force offline mode even if ANTHROPIC_API_KEY is set in the environment."""
    monkeypatch.setattr("app.llm.claude_client.get_anthropic", lambda: None)
    monkeypatch.setattr("app.graphs.nodes.route.get_anthropic", lambda: None, raising=False)


def _turn(
    message: str,
    conversation: list[ConversationMessage] | None = None,
    draft: ListingDraft | None = None,
) -> CopilotState:
    state: CopilotState = {"message": message, "lang": "en", "conversation": conversation or [], "draft": draft}
    # Buy and sell branches never touch the database; only RAG retrieval does.
    return run_copilot(cast(Session, None), state)


def _filled(model: Any) -> dict[str, Any]:
    return {k: v for k, v in model.model_dump().items() if v not in (None, "", [])}


def test_buy_prompt_extracts_filters_from_user_message_only() -> None:
    result = _turn("Looking to buy petrol, up to 100k, from 2020")

    assert result["intent"] == "buy_search"
    # "diesel" appears in the catalog hint embedded in the LLM prompt; it must not leak in.
    assert _filled(result["filters"]) == {"fuel": "petrol", "price_max": 100_000, "year_min": 2020}


def test_sell_prompt_extracts_listing_fields() -> None:
    result = _turn("Selling a Seat Altea 2012, 180k km, diesel, 19k")

    assert result["intent"] == "sell_listing"
    draft = result["listing_draft"]
    assert draft is not None
    assert (draft.make, draft.model, draft.year, draft.mileage, draft.fuel) == (
        "Seat",
        "Altea",
        2012,
        180_000,
        "diesel",
    )
    assert float(draft.price or 0) == 19_000


def test_sell_follow_up_keeps_intent_and_existing_draft() -> None:
    conversation = [
        ConversationMessage(role="user", content="Selling a Seat 2015"),
        ConversationMessage(role="assistant", content="Please provide the model. You can also buy …"),
        ConversationMessage(role="user", content="Leon"),
    ]

    result = _turn("Leon", conversation=conversation, draft=ListingDraft(make="Seat", year=2015))

    assert result["intent"] == "sell_listing"
    draft = result["listing_draft"]
    assert draft is not None
    assert (draft.make, draft.model, draft.year) == ("Seat", "Leon", 2015)
    assert draft.fuel is None  # previously invented from the catalog hint

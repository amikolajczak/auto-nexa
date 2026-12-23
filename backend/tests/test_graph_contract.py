"""The graph against a scripted CopilotModel: each branch, and what code (not the model) decides."""

import asyncio
from dataclasses import dataclass, field
from typing import cast

import pytest
from sqlalchemy.orm import Session

from app.domain.enums import BodyType, Fuel, Transmission
from app.graphs.copilot_graph import run_copilot
from app.graphs.i18n_msgs import msg
from app.graphs.state import CopilotState
from app.llm.contracts import ChatTurn, FilterExtraction, Intent, ListingFacts, LLMRefused, LLMUnavailable, TextSink
from app.schemas.copilot import ListingDraft
from app.schemas.listing import ListingFilters


@dataclass
class ScriptedModel:
    intent: Intent
    facts: ListingFacts = field(default_factory=ListingFacts)
    filters: FilterExtraction = field(default_factory=FilterExtraction)
    calls: list[str] = field(default_factory=list)
    seen_history: list[ChatTurn] = field(default_factory=list)
    seen_draft: dict[str, object] = field(default_factory=dict)
    raise_on_classify: Exception | None = None

    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        self.calls.append("classify")
        self.seen_history = history
        if self.raise_on_classify:
            raise self.raise_on_classify
        return self.intent

    async def extract_listing(
        self, message: str, history: list[ChatTurn], draft: dict[str, object], catalog_hint: str, lang: str
    ) -> ListingFacts:
        self.calls.append("extract_listing")
        self.seen_draft = draft
        return self.facts

    async def extract_filters(
        self, message: str, history: list[ChatTurn], catalog_hint: str, lang: str
    ) -> FilterExtraction:
        self.calls.append("extract_filters")
        return self.filters

    async def answer(self, question: str, passages: str, lang: str, on_text: TextSink | None = None) -> str:
        self.calls.append("answer")
        return "unused"


def _run(model: ScriptedModel, message: str = "hello", **state: object) -> CopilotState:
    base: CopilotState = {"message": message, "lang": "en", "history": [], "draft": None}
    return asyncio.run(run_copilot(cast(Session, None), {**base, **state}, model=model))  # type: ignore[typeddict-item]


def test_sell_merges_facts_into_the_draft_and_code_asks_for_the_next_field() -> None:
    model = ScriptedModel(Intent.SELL, facts=ListingFacts(model="Leon", fuel=Fuel.DIESEL))

    result = _run(model, "It's a Leon, diesel", draft=ListingDraft(make="Seat", year=2015))

    assert model.calls == ["classify", "extract_listing"]
    assert model.seen_draft["make"] == "Seat"  # the model sees what the user already filled in
    draft = result["listing_draft"]
    assert draft is not None
    assert (draft.make, draft.model, draft.year, draft.fuel) == ("Seat", "Leon", 2015, "diesel")
    assert result["missing_fields"][0] == "generation"
    assert result["assistant_message"].startswith("Almost done")


def test_a_generation_named_by_its_code_is_kept_when_the_extraction_leaves_it_out() -> None:
    model = ScriptedModel(Intent.SELL, facts=ListingFacts(make="Volkswagen", model="Golf", year=2016))

    result = _run(model, "Sprzedam VW Golfa VII z 2016")

    draft = result["listing_draft"]
    assert draft is not None
    assert draft.generation == "VII (2012-2020)"
    assert result["missing_fields"][0] == "mileage"


def test_buy_turns_extracted_criteria_into_filters() -> None:
    model = ScriptedModel(Intent.BUY, filters=FilterExtraction(fuel=Fuel.PETROL, price_max=100_000))

    result = _run(model, "petrol up to 100k")

    filters = result["filters"]
    assert filters is not None
    assert (filters.fuel, filters.price_max) == ("petrol", 100_000)
    assert result["assistant_message"] == msg("en", "buy_applied")


def test_buy_refines_the_current_search_instead_of_replacing_it() -> None:
    # "2017 or newer, automatic" after "diesel estate under 60k": only the new criteria are stated.
    model = ScriptedModel(Intent.BUY, filters=FilterExtraction(year_min=2017, transmission=Transmission.AUTOMATIC))
    current = ListingFilters(fuel=Fuel.DIESEL, body_type=BodyType.KOMBI, price_max=60_000, year_min=2010)

    result = _run(model, "2017 or newer, automatic", search=current)

    filters = result["filters"]
    assert filters is not None
    assert filters.model_dump(exclude_none=True) == {
        "fuel": "diesel",
        "body_type": "kombi",
        "price_max": 60_000,
        "year_min": 2017,  # a criterion the user restates replaces the old one
        "transmission": "automatic",
    }


def test_other_intent_gets_the_help_message_without_extraction() -> None:
    model = ScriptedModel(Intent.OTHER)

    result = _run(model)

    assert model.calls == ["classify"]
    assert result["assistant_message"] == msg("en", "other")


def test_unsupported_language_never_reaches_the_model() -> None:
    model = ScriptedModel(Intent.SELL)

    _run(model, "Wie lange kann ich eine Anzeige bearbeiten?")

    assert model.calls == []


def test_history_is_passed_to_the_model() -> None:
    model = ScriptedModel(Intent.OTHER)
    history = [ChatTurn("user", "Selling a Seat"), ChatTurn("assistant", "Which model?")]

    _run(model, "Leon", history=history)

    assert model.seen_history == history


@pytest.mark.parametrize("error", [LLMUnavailable("down"), LLMRefused("no")])
def test_model_errors_propagate_to_the_caller(error: Exception) -> None:
    with pytest.raises(type(error)):
        _run(ScriptedModel(Intent.OTHER, raise_on_classify=error))

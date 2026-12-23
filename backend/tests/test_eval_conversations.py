"""eval/conversations.py: the case set stays valid, and conversations are scored at their end."""

import asyncio
import json
from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.catalog.loader import list_generations
from app.graphs.nodes.route import REQUIRED_SELL_FIELDS
from app.llm.contracts import ChatTurn, FilterExtraction, Intent, ListingFacts
from app.llm.offline import OfflineCopilotModel
from app.schemas.copilot import ListingDraft
from app.schemas.listing import ListingFilters
from eval.conversations import CASES, KNOWN_TAGS, ConversationResult, run_conversation
from tests.factories import make_user


class Scripted(OfflineCopilotModel):
    """Returns a fixed intent and facts per message, and records what each turn was given."""

    def __init__(self, replies: dict[str, tuple[Intent, dict[str, Any]]]) -> None:
        self.replies = replies
        self.seen: list[tuple[str, dict[str, object], int]] = []

    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        return self.replies[message][0]

    async def extract_listing(
        self, message: str, history: list[ChatTurn], draft: dict[str, object], catalog_hint: str, lang: str
    ) -> ListingFacts:
        self.seen.append((message, draft, len(history)))
        return ListingFacts.model_validate(self.replies[message][1])

    async def extract_filters(
        self, message: str, history: list[ChatTurn], catalog_hint: str, lang: str
    ) -> FilterExtraction:
        return FilterExtraction.model_validate(self.replies[message][1])


GOLF = {"make": "Volkswagen", "model": "Golf", "generation": "VII (2012-2020)", "year": 2016}


def _run(
    db_session: Session, model: Scripted, turns: list[tuple[str, str]], expect: dict[str, Any]
) -> ConversationResult:
    case = {"id": "c", "lang": "pl", "turns": [{"user": u, "intent": i} for u, i in turns], "expect": expect}
    return asyncio.run(run_conversation(db_session, model, make_user(db_session).id, case))


def test_the_draft_and_the_stored_history_carry_over_between_turns(db_session: Session) -> None:
    model = Scripted({"Golf VII 2016": (Intent.SELL, GOLF), "benzyna": (Intent.SELL, {"fuel": "petrol"})})

    result = _run(
        db_session,
        model,
        [("Golf VII 2016", "sell_listing"), ("benzyna", "sell_listing")],
        {"draft": {"facts": {**GOLF, "fuel": "petrol"}, "next_missing": "mileage"}},
    )

    assert result.passed, result
    # The second turn saw the first turn's draft, as the form sends it, and the stored turn.
    assert model.seen[1][1]["make"] == "Volkswagen"
    assert model.seen[1][2] == 2


def test_the_search_carries_over_between_turns_as_the_ui_sends_it(db_session: Session) -> None:
    model = Scripted(
        {
            "diesel kombi": (Intent.BUY, {"fuel": "diesel", "body_type": "kombi"}),
            "do 60 tys": (Intent.BUY, {"price_max": 60000}),
        }
    )

    result = _run(
        db_session,
        model,
        [("diesel kombi", "buy_search"), ("do 60 tys", "buy_search")],
        {"filters": {"facts": {"fuel": "diesel", "body_type": "kombi", "price_max": 60000}}},
    )

    assert result.passed, result


def test_a_misrouted_turn_fails_and_leaves_no_draft(db_session: Session) -> None:
    model = Scripted({"Golf VII 2016": (Intent.OTHER, GOLF)})

    result = _run(
        db_session, model, [("Golf VII 2016", "sell_listing")], {"draft": {"facts": GOLF, "next_missing": "fuel"}}
    )

    assert result.wrong_intents == [{"turn": 1, "expected": "sell_listing", "got": "other"}]
    assert result.matched_facts == 0
    assert not result.passed


def test_a_sell_turn_scores_invented_facts_and_the_next_question(db_session: Session) -> None:
    model = Scripted({"Golf VII 2016 za 52 tys": (Intent.SELL, {**GOLF, "price": 52000})})

    result = _run(
        db_session,
        model,
        [("Golf VII 2016 za 52 tys", "sell_listing")],
        {"draft": {"facts": GOLF, "next_missing": "fuel"}},
    )

    assert result.invented == {"price": "52000"}
    assert result.next_missing == {"expected": "fuel", "got": "mileage"}
    assert result.matched_facts == result.expected_facts == 4


def test_a_knowledge_turn_without_a_source_fails(db_session: Session) -> None:
    model = Scripted({"Ile zdjęć mogę dodać?": (Intent.KNOWLEDGE, {})})

    result = _run(db_session, model, [("Ile zdjęć mogę dodać?", "knowledge_rag")], {})

    assert result.uncited_turns == [1]
    assert not result.passed


def test_every_case_in_the_set_is_well_formed() -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))
    intents = {intent.value for intent in Intent}

    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert case["lang"] in ("pl", "en"), case["id"]
        assert set(case.get("tags", [])) <= KNOWN_TAGS, case["id"]
        assert case["turns"] and all(turn["intent"] in intents for turn in case["turns"]), case["id"]
        assert set(case["expect"]) <= {"draft", "filters"}, case["id"]
        if "draft" in case["expect"]:
            expect = case["expect"]["draft"]
            facts = ListingDraft.model_validate(expect["facts"]).model_dump(include=set(expect["facts"]))
            assert expect["next_missing"] in [*REQUIRED_SELL_FIELDS, None], case["id"]
            if facts.get("generation"):
                assert facts["generation"] in list_generations(facts["make"], facts["model"]), case["id"]
        if "filters" in case["expect"]:
            ListingFilters.model_validate(case["expect"]["filters"]["facts"])


@pytest.mark.parametrize("field", ["make", "model", "year"])
def test_draft_expectations_name_the_car(field: str) -> None:
    # Without the car itself the "next question" check would be about nothing.
    for case in json.loads(CASES.read_text(encoding="utf-8")):
        if "draft" in case["expect"]:
            assert field in case["expect"]["draft"]["facts"], case["id"]

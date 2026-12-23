"""Scoring rules of eval/copilot.py: matched, wrong and invented facts."""

import asyncio
import json
from typing import Any

from app.domain.enums import Fuel
from app.llm.contracts import ChatTurn, FilterExtraction, Intent
from app.llm.offline import OfflineCopilotModel
from eval.copilot import CASES, KNOWN_TAGS, run_case, slice_report


class Fixed(OfflineCopilotModel):
    def __init__(self, intent: Intent, filters: FilterExtraction) -> None:
        self.intent, self.filters = intent, filters

    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        return self.intent

    async def extract_filters(
        self, message: str, history: list[ChatTurn], catalog_hint: str, lang: str
    ) -> FilterExtraction:
        return self.filters


def _case(**overrides: Any) -> dict[str, Any]:
    return {"id": "c", "message": "diesel", "intent": "buy_search", "expected": {"fuel": "diesel"}, **overrides}


def test_a_case_passes_with_the_right_intent_and_facts() -> None:
    result = asyncio.run(run_case(Fixed(Intent.BUY, FilterExtraction(fuel=Fuel.DIESEL)), _case()))

    assert result.passed and (result.matched_facts, result.expected_facts) == (1, 1)


def test_unstated_facts_count_as_invented_unless_allowed() -> None:
    model = Fixed(Intent.BUY, FilterExtraction(fuel=Fuel.DIESEL, city="Kraków"))

    assert asyncio.run(run_case(model, _case())).invented == {"city": "Kraków"}
    assert asyncio.run(run_case(model, _case(allowed_extra=["city"]))).passed


def test_extraction_is_scored_even_when_the_intent_is_wrong() -> None:
    result = asyncio.run(run_case(Fixed(Intent.OTHER, FilterExtraction(fuel=Fuel.DIESEL)), _case()))

    assert not result.passed and result.matched_facts == 1


def test_an_explicit_null_expectation_rejects_any_value() -> None:
    result = asyncio.run(
        run_case(Fixed(Intent.BUY, FilterExtraction(price_max=1)), _case(expected={"price_max": None}))
    )

    assert result.wrong == {"price_max": 1}


def test_slices_group_cases_by_tag_and_history() -> None:
    model = Fixed(Intent.BUY, FilterExtraction(fuel=Fuel.DIESEL))
    history = [{"role": "user", "content": "petrol"}, {"role": "assistant", "content": "Filters applied."}]
    cases = [
        _case(id="single"),
        _case(id="corrected", tags=["correction"], history=history),
        _case(id="wrong", tags=["correction"], expected={"fuel": "petrol"}),
    ]

    results = [asyncio.run(run_case(model, case)) for case in cases]

    assert slice_report(results) == {
        "correction": {"cases": 2, "passed": 1},
        "multi_turn": {"cases": 1, "passed": 1},
    }


def test_every_case_in_the_set_is_well_formed() -> None:
    cases = json.loads(CASES.read_text(encoding="utf-8"))

    assert len({case["id"] for case in cases}) == len(cases)
    for case in cases:
        assert Intent(case["intent"])
        assert set(case.get("tags", [])) <= KNOWN_TAGS, case["id"]
        assert all(turn["role"] in ("user", "assistant") for turn in case.get("history", [])), case["id"]

"""Scoring rules of eval/copilot.py: matched, wrong and invented facts."""

import asyncio
from typing import Any

from app.domain.enums import Fuel
from app.llm.contracts import ChatTurn, FilterExtraction, Intent
from app.llm.offline import OfflineCopilotModel
from eval.copilot import run_case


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

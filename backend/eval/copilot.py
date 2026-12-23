"""Copilot model contract eval: intent classification and fact extraction, with measured cost.

    python -m eval.copilot                                   # offline heuristics, free
    python -m eval.copilot --live                            # COPILOT_MODEL via the API (costs money)
    python -m eval.copilot --live --model claude-opus-5-5 --save opus
    python -m eval.copilot --check                           # exit 1 below eval/thresholds.json (CI)

Uses the production contract (app.llm.contracts.CopilotModel) with the same prompts, schemas
and catalog hints as the graph. Each case in copilot_cases.json gives the expected intent and,
for sell/buy cases, the facts that must be extracted; any other non-null fact counts as
invented unless listed in `allowed_extra` (implied facts such as fuel from "TDI"). A case
passes when the intent is right, every expected fact matches and nothing is invented.
Optional `tags` (correction, long, switch, distractor) group cases in the report's `slices`,
next to multi_turn for every case with history.
Retrieval quality is measured separately by `python -m eval.retrieval`.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import sys
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.catalog.resolve import catalog_hint_for_prompt  # noqa: E402
from app.core.config import get_settings  # noqa: E402
from app.core.logging import setup_logging  # noqa: E402
from app.llm.anthropic_model import AnthropicCopilotModel  # noqa: E402
from app.llm.claude_client import get_anthropic  # noqa: E402
from app.llm.contracts import ChatTurn, CopilotModel, Intent  # noqa: E402
from app.llm.offline import OfflineCopilotModel  # noqa: E402
from eval import gate  # noqa: E402
from eval.repeat import combine  # noqa: E402

CASES = Path(__file__).parent / "copilot_cases.json"
RESULTS = Path(__file__).parent / "results"

# USD per million tokens (input, output) on the first-party API, prompts under 100K tokens.
# Cache writes bill at 1.25x input, cache reads at 0.1x input.
PRICES = {
    "claude-haiku-5-5": (0.10, 0.50),
    "claude-sonnet-5-5": (2.00, 10.00),
    "claude-opus-5-5": (4.00, 20.00),
}


@dataclass
class Usage:
    calls: int = 0
    input: int = 0
    output: int = 0
    cache_write: int = 0
    cache_read: int = 0

    def add(self, usage: Any) -> None:
        self.calls += 1
        self.input += usage.input_tokens
        self.output += usage.output_tokens
        self.cache_write += getattr(usage, "cache_creation_input_tokens", 0) or 0
        self.cache_read += getattr(usage, "cache_read_input_tokens", 0) or 0

    def cost_usd(self, model: str) -> float | None:
        if model not in PRICES:
            return None
        per_in, per_out = (price / 1_000_000 for price in PRICES[model])
        return (
            self.input * per_in
            + self.cache_write * per_in * 1.25
            + self.cache_read * per_in * 0.1
            + self.output * per_out
        )


class _MeteredMessages:
    """Wraps `client.messages` to add up the usage of every response."""

    def __init__(self, messages: Any, usage: Usage) -> None:
        self._messages, self._usage = messages, usage

    async def parse(self, **kwargs: Any) -> Any:
        response = await self._messages.parse(**kwargs)
        self._usage.add(response.usage)
        return response

    async def create(self, **kwargs: Any) -> Any:
        response = await self._messages.create(**kwargs)
        self._usage.add(response.usage)
        return response


class _MeteredClient:
    def __init__(self, client: Any, usage: Usage) -> None:
        self.messages = _MeteredMessages(client.messages, usage)


@dataclass
class CaseResult:
    id: str
    intent: str
    expected_intent: str
    slices: list[str] = field(default_factory=list)
    extraction: bool = False
    expected_facts: int = 0
    matched_facts: int = 0
    wrong: dict[str, Any] = field(default_factory=dict)
    invented: dict[str, Any] = field(default_factory=dict)

    @property
    def intent_ok(self) -> bool:
        return self.intent == self.expected_intent

    @property
    def passed(self) -> bool:
        return self.intent_ok and not self.wrong and not self.invented


# Tags a case may carry; a typo would otherwise open a new slice of its own.
KNOWN_TAGS = {"correction", "long", "switch", "distractor"}


def case_slices(case: dict[str, Any]) -> list[str]:
    """Groups a case is reported under: its `tags`, plus multi_turn when it has history."""
    return sorted({*case.get("tags", []), *(["multi_turn"] if case.get("history") else [])})


def slice_report(results: list[CaseResult]) -> dict[str, dict[str, int]]:
    names = sorted({name for r in results for name in r.slices})
    return {
        name: {
            "cases": sum(name in r.slices for r in results),
            "passed": sum(name in r.slices and r.passed for r in results),
        }
        for name in names
    }


async def run_case(model: CopilotModel, case: dict[str, Any]) -> CaseResult:
    history = [ChatTurn(turn["role"], turn["content"]) for turn in case.get("history", [])]
    expected_intent = Intent(case["intent"])
    intent = await model.classify(case["message"], history, "pl")
    result = CaseResult(case["id"], intent.value, expected_intent.value, case_slices(case))
    if expected_intent not in (Intent.SELL, Intent.BUY):
        return result

    # Extraction is scored even when classification failed, so the two are measured separately.
    result.extraction = True
    draft = case.get("draft", {})
    extracted: BaseModel = (
        await model.extract_listing(case["message"], history, draft, catalog_hint_for_prompt(draft), "pl")
        if expected_intent is Intent.SELL
        else await model.extract_filters(case["message"], history, catalog_hint_for_prompt({}), "pl")
    )
    got = extracted.model_dump(mode="json")
    expected: dict[str, Any] = case.get("expected", {})
    for name, value in expected.items():
        if value is None:
            if got.get(name) is not None:
                result.wrong[name] = got[name]
            continue
        result.expected_facts += 1
        if got.get(name) == value:
            result.matched_facts += 1
        else:
            result.wrong[name] = {"expected": value, "got": got.get(name)}
    allowed = set(expected) | set(case.get("allowed_extra", []))
    result.invented = {name: value for name, value in got.items() if value is not None and name not in allowed}
    return result


async def _run_all(model: CopilotModel, cases: list[dict[str, Any]]) -> list[CaseResult]:
    # One case at a time: the order of API calls stays reproducible and rate limits are not hit.
    return [await run_case(model, case) for case in cases]


def build_report(results: list[CaseResult], model_name: str, usage: Usage | None) -> dict[str, Any]:
    extraction = [r for r in results if r.extraction]
    expected_facts = sum(r.expected_facts for r in extraction)
    return {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": model_name,
        "cases": len(results),
        "passed": sum(r.passed for r in results),
        "intent_accuracy": round(sum(r.intent_ok for r in results) / len(results), 3),
        "fact_recall": round(sum(r.matched_facts for r in extraction) / expected_facts, 3) if expected_facts else None,
        "cases_with_invented_facts": sum(bool(r.invented) for r in extraction),
        "slices": slice_report(results),
        "usage": vars(usage) if usage else None,
        "cost_usd": round(cost, 4) if usage and (cost := usage.cost_usd(model_name)) is not None else None,
        "failures": [
            {
                "id": r.id,
                "intent": r.intent if r.intent_ok else {"expected": r.expected_intent, "got": r.intent},
                "wrong": r.wrong,
                "invented": r.invented,
            }
            for r in results
            if not r.passed
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="call the API (costs money)")
    parser.add_argument("--model", help="model id for --live (default: COPILOT_MODEL)")
    parser.add_argument("--save", metavar="NAME", help="write results/copilot-NAME.json")
    parser.add_argument("--check", action="store_true", help="exit 1 below the minimums in eval/thresholds.json")
    parser.add_argument("--runs", type=int, default=1, help="repeat N times; report means and a pass rate per case")
    args = parser.parse_args()
    setup_logging("console", stream=sys.stderr)

    model_name = (args.model or get_settings().copilot_model) if args.live else "offline"
    client = get_anthropic() if args.live else None
    if args.live and client is None:
        parser.error("--live needs ANTHROPIC_API_KEY")

    cases = json.loads(CASES.read_text(encoding="utf-8"))
    reports = []
    for _ in range(args.runs):
        # Usage is counted per run, so each run reports its own cost.
        usage = Usage() if args.live else None
        model: CopilotModel = (
            AnthropicCopilotModel(_MeteredClient(client, usage), model_name)  # type: ignore[arg-type]
            if usage is not None
            else OfflineCopilotModel()
        )
        reports.append(build_report(asyncio.run(_run_all(model, cases)), model_name, usage))
    report = combine(reports, [case["id"] for case in cases])
    output = json.dumps(report, indent=2, ensure_ascii=False)
    print(output)
    if args.save:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / f"copilot-{args.save}.json").write_text(output + "\n", encoding="utf-8")
    if args.check:
        return gate.enforce("copilot-live" if args.live else "copilot-offline", report)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

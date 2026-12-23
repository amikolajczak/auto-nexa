"""Copilot extraction check: offline heuristics by default, the configured model with EVAL_LIVE=1.

Uses the production contract (app.llm.contracts.CopilotModel), so the live run exercises the
same prompts and schemas as the API. Retrieval quality is measured by `python -m eval.retrieval`.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Any

from pydantic import BaseModel

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.catalog.resolve import catalog_hint_for_prompt  # noqa: E402
from app.llm.contracts import CopilotModel  # noqa: E402
from app.llm.factory import get_copilot_model  # noqa: E402
from app.llm.offline import OfflineCopilotModel  # noqa: E402


def load_json(name: str) -> list[dict[str, Any]]:
    return json.loads((Path(__file__).parent / name).read_text(encoding="utf-8"))


def _matches(result: dict[str, Any], expected: dict[str, Any]) -> bool:
    return all(result.get(key) == value for key, value in expected.items() if key != "intent")


def score(model: CopilotModel, case: dict[str, Any], kind: str) -> bool:
    message, expected = case["message"], case["expected"]
    if model.classify(message, [], "pl") != expected["intent"]:
        return False
    hint = catalog_hint_for_prompt({})
    extracted: BaseModel = (
        model.extract_listing(message, [], {}, hint, "pl")
        if kind == "sell"
        else model.extract_filters(message, [], hint, "pl")
    )
    return _matches(extracted.model_dump(mode="json"), expected)


def main() -> None:
    live = os.getenv("EVAL_LIVE", "0") == "1"
    model = get_copilot_model() if live else OfflineCopilotModel()
    report: dict[str, Any] = {"mode": "live" if live else "offline"}
    failed = False
    for kind in ("sell", "buy"):
        cases = load_json(f"{kind}_cases.json")
        passed = sum(score(model, case, kind) for case in cases)
        report[kind] = {"passed": passed, "total": len(cases), "rate": passed / len(cases)}
        failed |= passed < len(cases)
    print(json.dumps(report, indent=2))
    if failed:
        sys.exit(1)


if __name__ == "__main__":
    main()

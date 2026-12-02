"""Eval harness for sell/buy extraction (offline heuristics, or live Claude with EVAL_LIVE=1).

Retrieval quality is measured separately by `python -m eval.retrieval`.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.llm.claude_client import claude_json, stub_response  # noqa: E402


def load_json(name: str):
    return json.loads((Path(__file__).parent / name).read_text(encoding="utf-8"))


def score_sell(case: dict, live: bool) -> bool:
    msg = case["message"]
    expected = case["expected"]
    if live:
        raw = claude_json(
            "Extract car listing JSON with intent sell_listing.",
            msg,
            '{"intent":"sell_listing","listing_draft":{"make":"","model":"","year":0,"fuel":"","price":0}}',
        )
        draft = raw.get("listing_draft") or raw
        intent = raw.get("intent", "sell_listing")
    else:
        raw = stub_response(msg)
        draft = raw.get("listing_draft") or {}
        intent = raw.get("intent")
    if intent != expected.get("intent", "sell_listing"):
        return False
    for key in ("make", "model", "year", "fuel", "price"):
        if key in expected and draft.get(key) != expected[key]:
            return False
    return True


def score_buy(case: dict, live: bool) -> bool:
    msg = case["message"]
    expected = case["expected"]
    if live:
        raw = claude_json(
            "Extract search filters JSON with intent buy_search.",
            msg,
            '{"intent":"buy_search","filters":{"year_min":0,"price_max":0,"fuel":""}}',
        )
        filters = raw.get("filters") or {}
        intent = raw.get("intent")
    else:
        raw = stub_response(msg)
        filters = raw.get("filters") or {}
        intent = raw.get("intent")
    if intent != expected.get("intent", "buy_search"):
        return False
    for key, val in expected.items():
        if key == "intent":
            continue
        if filters.get(key) != val:
            return False
    return True


def main() -> None:
    live = os.getenv("EVAL_LIVE", "0") == "1"
    sell = load_json("sell_cases.json")
    buy = load_json("buy_cases.json")

    sell_pass = sum(1 for c in sell if score_sell(c, live))
    buy_pass = sum(1 for c in buy if score_buy(c, live))

    report = {
        "mode": "live" if live else "stub",
        "sell": {"passed": sell_pass, "total": len(sell), "rate": sell_pass / len(sell)},
        "buy": {"passed": buy_pass, "total": len(buy), "rate": buy_pass / len(buy)},
    }
    print(json.dumps(report, indent=2))
    if sell_pass < len(sell) or buy_pass < len(buy):
        sys.exit(1)


if __name__ == "__main__":
    main()

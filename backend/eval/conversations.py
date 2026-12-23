"""Whole-conversation eval: scripted conversations through the production turn, scored at the end.

    python -m eval.conversations                        # offline heuristics, free
    python -m eval.conversations --live                 # COPILOT_MODEL via the API (costs money)
    python -m eval.conversations --check                # exit 1 below eval/thresholds.json (CI)

`eval.copilot` scores single model calls given a written history. This eval runs each
conversation in conversation_cases.json turn by turn through `app.services.copilot_turns.run_turn`,
the function the API calls. The history comes from the stored thread, the graph merges the
draft, and the draft and the search go back the way the UI sends them: it holds the last
listing_draft and filters and sends both with the next message. The knowledge base is indexed and the turns are stored
inside one transaction, rolled back at the end.

A conversation passes when:

- the intent of every turn is right;
- every knowledge turn cites a source;
- the final draft (sell) or filters (buy) hold the expected facts and nothing that was not
  said (`allowed_extra` lists implied facts);
- the copilot asks for the expected field next (`next_missing`; null means the draft is complete).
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
from sqlalchemy import text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import setup_logging  # noqa: E402
from app.core.security import hash_password  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.llm.anthropic_model import AnthropicCopilotModel  # noqa: E402
from app.llm.claude_client import get_anthropic  # noqa: E402
from app.llm.contracts import CopilotModel, Intent  # noqa: E402
from app.llm.offline import OfflineCopilotModel  # noqa: E402
from app.models.user import User  # noqa: E402
from app.rag.embeddings import describe_embeddings, embedding_dims  # noqa: E402
from app.rag.ingest import reindex_knowledge  # noqa: E402
from app.schemas.copilot import ListingDraft  # noqa: E402
from app.schemas.listing import ListingFilters  # noqa: E402
from app.services.copilot_turns import run_turn  # noqa: E402
from eval import gate  # noqa: E402
from eval.copilot import Usage, _MeteredClient  # noqa: E402
from eval.repeat import combine  # noqa: E402
from eval.retrieval import knowledge_dir  # noqa: E402

CASES = Path(__file__).parent / "conversation_cases.json"
RESULTS = Path(__file__).parent / "results"

# Set by code when the draft is complete, not stated by the user.
CODE_SET = {"title"}
KNOWN_TAGS = {"correction", "long", "switch", "distractor", "knowledge"}


@dataclass
class ConversationResult:
    id: str
    turns: int
    tags: list[str]
    wrong_intents: list[dict[str, Any]] = field(default_factory=list)
    uncited_turns: list[int] = field(default_factory=list)
    expected_facts: int = 0
    matched_facts: int = 0
    wrong: dict[str, Any] = field(default_factory=dict)
    invented: dict[str, Any] = field(default_factory=dict)
    next_missing: dict[str, Any] | None = None

    @property
    def passed(self) -> bool:
        return not (self.wrong_intents or self.uncited_turns or self.wrong or self.invented or self.next_missing)


def _normalized(schema: type[BaseModel], facts: dict[str, Any]) -> dict[str, Any]:
    """Expected facts in the form the result has them (e.g. a price as the JSON of a Decimal)."""
    return schema.model_validate(facts).model_dump(mode="json", include=set(facts))


def score_facts(
    result: ConversationResult, got: dict[str, Any], expect: dict[str, Any], schema: type[BaseModel]
) -> None:
    expected = _normalized(schema, expect.get("facts", {}))
    for name, value in expected.items():
        result.expected_facts += 1
        if got.get(name) == value:
            result.matched_facts += 1
        else:
            result.wrong[name] = {"expected": value, "got": got.get(name)}
    allowed = set(expected) | set(expect.get("allowed_extra", [])) | CODE_SET
    result.invented = {name: value for name, value in got.items() if value not in (None, []) and name not in allowed}


async def run_conversation(db: Session, model: CopilotModel, user_id: int, case: dict[str, Any]) -> ConversationResult:
    unknown = set(case.get("tags", [])) - KNOWN_TAGS
    if unknown:
        raise ValueError(f"{case['id']}: unknown tags {sorted(unknown)}")
    turns: list[dict[str, Any]] = case["turns"]
    result = ConversationResult(case["id"], len(turns), sorted(case.get("tags", [])))
    thread_id = None
    draft: ListingDraft | None = None
    filters: ListingFilters | None = None
    missing: list[str] = []
    for number, turn in enumerate(turns, start=1):
        outcome = await run_turn(
            db,
            user_id=user_id,
            thread_id=thread_id,
            message=turn["user"],
            draft=draft,
            search=filters,
            lang=case["lang"],
            model=model,
        )
        thread_id = outcome.thread_id
        state = outcome.result
        intent = Intent(state.get("intent", Intent.OTHER))
        if intent != Intent(turn["intent"]):
            result.wrong_intents.append({"turn": number, "expected": turn["intent"], "got": intent.value})
        if intent is Intent.KNOWLEDGE and not state.get("sources"):
            result.uncited_turns.append(number)
        # The UI keeps the last draft and the last filters and sends both with the next message.
        if state.get("listing_draft") is not None:
            draft = state["listing_draft"]
            missing = state.get("missing_fields", [])
        if state.get("filters") is not None:
            filters = state["filters"]

    expect: dict[str, Any] = case["expect"]
    if "draft" in expect:
        got = draft.model_dump(mode="json") if draft else {}
        score_facts(result, got, expect["draft"], ListingDraft)
        asked = missing[0] if missing else None
        if asked != expect["draft"].get("next_missing"):
            result.next_missing = {"expected": expect["draft"].get("next_missing"), "got": asked}
    if "filters" in expect:
        got = filters.model_dump(mode="json") if filters else {}
        score_facts(result, got, expect["filters"], ListingFilters)
    return result


def slice_report(results: list[ConversationResult]) -> dict[str, dict[str, int]]:
    names = sorted({name for r in results for name in r.tags})
    return {
        name: {
            "conversations": sum(name in r.tags for r in results),
            "passed": sum(name in r.tags and r.passed for r in results),
        }
        for name in names
    }


async def _run_all(
    db: Session, model: CopilotModel, user_id: int, cases: list[dict[str, Any]]
) -> list[ConversationResult]:
    # One conversation and one turn at a time: reproducible call order, no rate-limit bursts.
    return [await run_conversation(db, model, user_id, case) for case in cases]


def evaluate(model: CopilotModel, cases: list[dict[str, Any]]) -> list[ConversationResult]:
    with engine.connect() as connection:
        transaction = connection.begin()
        db = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            db.execute(text("DELETE FROM document_chunks"))
            db.execute(text(f"ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector({embedding_dims()})"))
            reindex_knowledge(db, knowledge_dir=str(knowledge_dir()), force=True)
            user = User(
                email="eval-conversations@example.com",
                password_hash=hash_password("not-used-for-login"),
                first_name="Eval",
                last_name="Conversations",
                phone="+48500100200",
                email_verified=True,
            )
            db.add(user)
            db.flush()
            return asyncio.run(_run_all(db, model, user.id, cases))
        finally:
            db.close()
            transaction.rollback()


def report(results: list[ConversationResult], model_name: str, usage: Usage | None) -> dict[str, Any]:
    turns = sum(r.turns for r in results)
    expected_facts = sum(r.expected_facts for r in results)
    cost = usage.cost_usd(model_name) if usage else None
    return {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "model": model_name,
        # Knowledge turns depend on retrieval; recorded so runs in different setups compare.
        "retrieval": {"mode": get_settings().retrieval_mode, "embeddings": describe_embeddings()},
        "conversations": len(results),
        "turns": turns,
        "passed": sum(r.passed for r in results),
        "turn_intent_accuracy": round(1 - sum(len(r.wrong_intents) for r in results) / turns, 3),
        "final_fact_recall": round(sum(r.matched_facts for r in results) / expected_facts, 3)
        if expected_facts
        else None,
        "conversations_with_invented_facts": sum(bool(r.invented) for r in results),
        "slices": slice_report(results),
        "usage": vars(usage) if usage else None,
        "cost_usd": round(cost, 4) if cost is not None else None,
        "failures": [
            {
                key: value
                for key, value in {
                    "id": r.id,
                    "wrong_intents": r.wrong_intents,
                    "uncited_turns": r.uncited_turns,
                    "wrong": r.wrong,
                    "invented": r.invented,
                    "next_missing": r.next_missing,
                }.items()
                if value
            }
            for r in results
            if not r.passed
        ],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="call the API (costs money)")
    parser.add_argument("--model", help="model id for --live (default: COPILOT_MODEL)")
    parser.add_argument("--save", metavar="NAME", help="write results/conversations-NAME.json")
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
        reports.append(report(evaluate(model, cases), model_name, usage))
    output = json.dumps(combine(reports, [case["id"] for case in cases]), indent=2, ensure_ascii=False)
    print(output)
    if args.save:
        RESULTS.mkdir(exist_ok=True)
        (RESULTS / f"conversations-{args.save}.json").write_text(output + "\n", encoding="utf-8")
    if args.check:
        return gate.enforce("conversations-live" if args.live else "conversations-offline", json.loads(output))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

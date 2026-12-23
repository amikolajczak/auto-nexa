"""Retrieval evaluation: recall@k and MRR per scenario, plus latency.

    python -m eval.retrieval                # print a report
    python -m eval.retrieval --save NAME    # also write eval/results/retrieval-NAME.json
    python -m eval.retrieval --check        # exit 1 below the minimums in eval/thresholds.json (CI)

Scenarios:
- same-language: the question is searched in the corpus of its own language (the normal path).
- cross-language: the question is searched in the other corpus (language detection failed or
  was unsure and the UI language differs). Measures how much the embedding model bridges languages.

The whole run happens inside a transaction that is rolled back, so the knowledge index of
the target database is left untouched. A relevant result is identified by (file, section
index); several chunks of the same section count once.
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import get_args

from sqlalchemy import text
from sqlalchemy.orm import Session

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app.core.config import get_settings  # noqa: E402
from app.core.logging import setup_logging  # noqa: E402
from app.db.session import engine  # noqa: E402
from app.models.document import DocumentChunk  # noqa: E402
from app.rag.embeddings import describe_embeddings, embedding_dims  # noqa: E402
from app.rag.ingest import reindex_knowledge  # noqa: E402
from app.rag.languages import KNOWLEDGE_LANGUAGES, Language  # noqa: E402
from app.rag.retrieve import SearchMode, retrieve_chunks  # noqa: E402
from eval import gate  # noqa: E402

CASES_FILE = Path(__file__).parent / "retrieval_cases.json"
RESULTS_DIR = Path(__file__).parent / "results"
Section = tuple[str, int]


@dataclass
class ScenarioReport:
    cases: int = 0
    hit_at_1: float = 0.0
    recall_at_k: float = 0.0
    mrr: float = 0.0
    failures: list[str] = field(default_factory=list)


def knowledge_dir() -> Path:
    candidates = [Path(get_settings().knowledge_dir), ROOT.parent / "knowledge"]
    return next(path for path in candidates if (path / KNOWLEDGE_LANGUAGES[0]).is_dir())


def section_index(root: Path) -> dict[tuple[str, str], int]:
    """Map (language-qualified path, '##' heading text) to the heading's 1-based position."""
    index: dict[tuple[str, str], int] = {}
    for lang in KNOWLEDGE_LANGUAGES:
        for path in (root / lang).glob("*.md"):
            headings = [
                line[3:].strip() for line in path.read_text(encoding="utf-8").splitlines() if line.startswith("## ")
            ]
            for position, heading in enumerate(headings, start=1):
                index[(f"{lang}/{path.name}", heading)] = position
    return index


def ranked_sections(chunks: list[DocumentChunk], sections: dict[tuple[str, str], int]) -> list[Section]:
    ranked: list[Section] = []
    for chunk in chunks:
        path = chunk.document.path
        section = (path.split("/", 1)[1], sections.get((path, chunk.heading or ""), 0))
        if section not in ranked:
            ranked.append(section)
    return ranked


def other_language(lang: Language) -> Language:
    return next(candidate for candidate in KNOWLEDGE_LANGUAGES if candidate != lang)


def evaluate(db: Session, k: int, mode: SearchMode) -> dict:
    cases = json.loads(CASES_FILE.read_text(encoding="utf-8"))["cases"]
    sections = section_index(knowledge_dir())
    scenarios = {"same-language": ScenarioReport(), "cross-language": ScenarioReport()}
    latencies_ms: list[float] = []
    best_distance: dict[str, list[float]] = {"in-scope": [], "out-of-scope": []}

    for case in cases:
        expected: set[Section] = {tuple(item) for item in case["expected"]}
        for scenario, corpus in (("same-language", case["lang"]), ("cross-language", other_language(case["lang"]))):
            started = time.perf_counter()
            rows = retrieve_chunks(db, case["question"], language=corpus, top_k=k * 3, mode=mode)
            latencies_ms.append((time.perf_counter() - started) * 1000)
            if scenario == "same-language" and rows:
                best_distance["in-scope" if expected else "out-of-scope"].append(rows[0].distance)
            if not expected:
                continue
            ranked = ranked_sections([row.chunk for row in rows], sections)[:k]
            report = scenarios[scenario]
            report.cases += 1
            rank = next((position for position, section in enumerate(ranked, start=1) if section in expected), None)
            if rank == 1:
                report.hit_at_1 += 1
            if rank is not None:
                report.recall_at_k += 1
                report.mrr += 1 / rank
            else:
                report.failures.append(case["id"])

    for report in scenarios.values():
        if report.cases:
            report.hit_at_1 /= report.cases
            report.recall_at_k /= report.cases
            report.mrr /= report.cases

    return {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "embeddings": describe_embeddings(),
        "mode": mode,
        "k": k,
        "scenarios": {name: asdict(report) for name, report in scenarios.items()},
        "latency_ms": {
            "median": round(statistics.median(latencies_ms), 1),
            "p95": round(statistics.quantiles(latencies_ms, n=20)[18], 1),
        },
        "best_cosine_distance": {
            name: {
                "min": round(min(values), 3),
                "median": round(statistics.median(values), 3),
                "max": round(max(values), 3),
            }
            for name, values in best_distance.items()
            if values
        },
        "threshold_sweep": threshold_sweep(best_distance["in-scope"], best_distance["out-of-scope"]),
    }


def threshold_sweep(in_scope: list[float], out_of_scope: list[float], steps: int = 12) -> list[dict[str, float]]:
    """For candidate max-distance thresholds: share of answerable questions kept vs off-topic rejected.

    A question is kept when its best match is within the threshold. Same-language scenario only,
    because that is the production path (the question's language is detected).
    """
    if not in_scope or not out_of_scope:
        return []
    low, high = min(in_scope + out_of_scope), max(in_scope + out_of_scope)
    candidates = [low + (high - low) * i / steps for i in range(steps + 1)]
    return [
        {
            "max_distance": round(t, 3),
            "answerable_kept": round(sum(d <= t for d in in_scope) / len(in_scope), 3),
            "off_topic_rejected": round(sum(d > t for d in out_of_scope) / len(out_of_scope), 3),
        }
        for t in candidates
    ]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--k", type=int, default=5)
    parser.add_argument("--mode", choices=get_args(SearchMode), default=get_settings().retrieval_mode)
    parser.add_argument("--save", metavar="NAME", help="write eval/results/retrieval-NAME.json")
    parser.add_argument("--check", action="store_true", help="exit 1 below the minimums in eval/thresholds.json")
    args = parser.parse_args()
    # stdout carries the JSON report; logs must not be mixed into it.
    setup_logging(get_settings().log_format, stream=sys.stderr)

    with engine.connect() as connection:
        transaction = connection.begin()
        db = Session(bind=connection, join_transaction_mode="create_savepoint")
        try:
            # Size the vector column for the provider under test. DDL is transactional in
            # PostgreSQL, so models with different dimensions can be compared without a migration.
            db.execute(text("DELETE FROM document_chunks"))
            db.execute(text(f"ALTER TABLE document_chunks ALTER COLUMN embedding TYPE vector({embedding_dims()})"))
            reindex_knowledge(db, knowledge_dir=str(knowledge_dir()), force=True)
            report = evaluate(db, args.k, args.mode)
        finally:
            db.close()
            transaction.rollback()

    print(json.dumps(report, indent=2, ensure_ascii=False))
    if args.save:
        RESULTS_DIR.mkdir(exist_ok=True)
        (RESULTS_DIR / f"retrieval-{args.save}.json").write_text(
            json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
    return gate.enforce("retrieval", report["scenarios"]) if args.check else 0


if __name__ == "__main__":
    raise SystemExit(main())

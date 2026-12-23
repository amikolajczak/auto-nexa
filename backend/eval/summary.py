"""Markdown summary of eval reports, for the GitHub Actions job summary.

python -m eval.summary eval/results/retrieval-ci.json eval/results/copilot-ci.json >> "$GITHUB_STEP_SUMMARY"
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


def _retrieval(report: dict[str, Any]) -> list[str]:
    embeddings = report.get("embeddings", {})
    lines = [
        f"### Retrieval / {embeddings.get('model', '?')} / {report.get('mode', '?')} / {report.get('date', '')}",
        "",
        "| Scenario | hit@1 | recall@k | MRR | Failures |",
        "|---|---|---|---|---|",
    ]
    for name, scenario in report["scenarios"].items():
        lines.append(
            f"| {name} | {scenario['hit_at_1']:.3f} | {scenario['recall_at_k']:.3f} | {scenario['mrr']:.3f} "
            f"| {', '.join(scenario['failures']) or '-'} |"
        )
    return lines


def _copilot(report: dict[str, Any]) -> list[str]:
    cost = report.get("cost_usd")
    lines = [
        f"### Copilot / {report['model']} / {report.get('date', '')}",
        "",
        "| Passed | Intent accuracy | Fact recall | Cases with invented facts | Cost |",
        "|---|---|---|---|---|",
        f"| {report['passed']} / {report['cases']} | {report['intent_accuracy']} | {report['fact_recall']} "
        f"| {report['cases_with_invented_facts']} | {f'${cost}' if cost is not None else '-'} |",
    ]
    failed = list(dict.fromkeys(failure["id"] for failure in report.get("failures", [])))  # once per case
    if failed:
        lines += ["", f"Failed cases: {', '.join(failed)}"]
    return lines


def _conversations(report: dict[str, Any]) -> list[str]:
    cost = report.get("cost_usd")
    lines = [
        f"### Conversations / {report['model']} / {report.get('date', '')}",
        "",
        "| Passed | Turns | Turn intent accuracy | Final fact recall | With invented facts | Cost |",
        "|---|---|---|---|---|---|",
        f"| {report['passed']} / {report['conversations']} | {report['turns']} | {report['turn_intent_accuracy']} "
        f"| {report['final_fact_recall']} | {report['conversations_with_invented_facts']} "
        f"| {f'${cost}' if cost is not None else '-'} |",
    ]
    failed = list(dict.fromkeys(failure["id"] for failure in report.get("failures", [])))  # once per case
    if failed:
        lines += ["", f"Failed conversations: {', '.join(failed)}"]
    return lines


def _stability(report: dict[str, Any]) -> list[str]:
    """For a report over several runs: which cases did not pass every time."""
    if report.get("runs", 1) == 1:
        return []
    lines = ["", f"{report['runs']} runs; metrics are means."]
    if report["unstable"]:
        lines.append("Unstable: " + ", ".join(f"{case} ({rate})" for case, rate in report["unstable"].items()))
    if report["failed_every_run"]:
        lines.append("Failed every run: " + ", ".join(report["failed_every_run"]))
    return lines


def _render(report: dict[str, Any]) -> list[str]:
    if "scenarios" in report:
        return _retrieval(report)
    lines = _conversations(report) if "conversations" in report else _copilot(report)
    return lines + _stability(report)


def main(paths: list[str]) -> int:
    for path in paths:
        report = json.loads(Path(path).read_text(encoding="utf-8"))
        print("\n".join(_render(report)), end="\n\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))

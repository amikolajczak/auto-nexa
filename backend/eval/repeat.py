"""Combine several runs of one eval into a report with a pass rate per case.

A live model does not answer the same way every time, so a single run says how one sample
went. With `--runs N` each eval runs N times, and this module reports:

- the mean of every metric, which the quality gate checks, and the value per run;
- per case, how many runs it passed, so unstable cases are told apart from cases that
  fail every time;
- the total usage and cost.
"""

from __future__ import annotations

from typing import Any

# Metrics that are not averaged: identity and bookkeeping.
_NOT_AVERAGED = {"runs", "cases", "conversations", "turns"}


def _mean(values: list[float]) -> float:
    return round(sum(values) / len(values), 3)


def combine(reports: list[dict[str, Any]], case_ids: list[str]) -> dict[str, Any]:
    """One report from runs of the same cases. A single run is returned as it is."""
    if len(reports) == 1:
        return reports[0]
    last = reports[-1]
    combined: dict[str, Any] = {
        key: value for key, value in last.items() if key not in {"failures", "usage", "cost_usd"}
    }
    combined["runs"] = len(reports)
    for key, value in last.items():
        if isinstance(value, int | float) and not isinstance(value, bool) and key not in _NOT_AVERAGED:
            values = [report[key] for report in reports]
            combined[key] = _mean(values)
            combined[f"{key}_per_run"] = values
    if "slices" in last:
        combined["slices"] = {
            name: {**slice_, "passed": _mean([report["slices"][name]["passed"] for report in reports])}
            for name, slice_ in last["slices"].items()
        }

    failed = [{failure["id"] for failure in report["failures"]} for report in reports]
    passes = {case_id: sum(case_id not in run for run in failed) for case_id in case_ids}
    combined["failed_every_run"] = sorted(case_id for case_id, n in passes.items() if n == 0)
    combined["unstable"] = {
        case_id: f"{n}/{len(reports)}" for case_id, n in sorted(passes.items()) if 0 < n < len(reports)
    }

    usages = [report["usage"] for report in reports if report.get("usage")]
    if usages:
        combined["usage"] = {key: sum(usage[key] for usage in usages) for key in usages[0]}
    costs = [report["cost_usd"] for report in reports if report.get("cost_usd") is not None]
    combined["cost_usd"] = round(sum(costs), 4) if costs else None
    combined["failures"] = [
        {"run": n, **failure} for n, report in enumerate(reports, 1) for failure in report["failures"]
    ]
    return combined

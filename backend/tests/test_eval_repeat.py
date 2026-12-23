"""eval/repeat.py: several runs of one eval become means plus a pass rate per case."""

from typing import Any

from eval.repeat import combine


def _run(passed: int, failed: list[str], cost: float) -> dict[str, Any]:
    return {
        "model": "m",
        "cases": 3,
        "passed": passed,
        "fact_recall": passed / 3,
        "slices": {"correction": {"cases": 2, "passed": passed - 1}},
        "usage": {"calls": 6, "input": 100},
        "cost_usd": cost,
        "failures": [{"id": case_id} for case_id in failed],
    }


def test_a_single_run_is_reported_as_it_is() -> None:
    run = _run(2, ["b"], 0.01)

    assert combine([run], ["a", "b", "c"]) is run


def test_runs_are_averaged_and_unstable_cases_told_apart_from_failing_ones() -> None:
    report = combine([_run(2, ["c"], 0.01), _run(1, ["b", "c"], 0.02)], ["a", "b", "c"])

    assert report["runs"] == 2
    assert (report["passed"], report["passed_per_run"]) == (1.5, [2, 1])
    assert report["cases"] == 3  # a count, not a metric
    assert report["slices"]["correction"] == {"cases": 2, "passed": 0.5}
    assert report["failed_every_run"] == ["c"]
    assert report["unstable"] == {"b": "1/2"}
    assert (report["cost_usd"], report["usage"]) == (0.03, {"calls": 12, "input": 200})
    assert [failure["run"] for failure in report["failures"]] == [1, 2, 2]

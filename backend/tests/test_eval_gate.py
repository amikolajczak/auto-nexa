"""Eval quality gate: thresholds file and failure detection."""

from eval.gate import failures, thresholds


def test_metrics_at_or_above_the_minimum_pass() -> None:
    values = {"same-language": {"mrr": 0.9, "recall_at_k": 0.95}}

    assert failures(values, {"same-language.mrr": 0.85, "same-language.recall_at_k": 0.95}) == []


def test_a_metric_below_the_minimum_fails() -> None:
    problems = failures({"passed": 12}, {"passed": 13})

    assert problems == ["passed: 12 is below the minimum 13"]


def test_a_missing_or_non_numeric_metric_fails_rather_than_passing_silently() -> None:
    assert failures({"fact_recall": None}, {"fact_recall": 0.5, "renamed": 1})[0].startswith("fact_recall: missing")
    assert len(failures({}, {"a.b": 1})) == 1


def test_every_gated_section_exists_and_holds_numbers() -> None:
    for section in ("retrieval", "copilot-offline", "copilot-live"):
        minimums = thresholds(section)
        assert minimums and all(isinstance(value, int | float) for value in minimums.values())

"""Quality gate for eval reports: every metric must reach its minimum in thresholds.json.

Keys are dotted paths into the values checked, e.g. `same-language.mrr`. A metric missing
from the report fails the gate, so a renamed field cannot silently switch a check off.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

THRESHOLDS = Path(__file__).parent / "thresholds.json"


def thresholds(section: str) -> dict[str, float]:
    return json.loads(THRESHOLDS.read_text(encoding="utf-8"))[section]


def failures(values: dict[str, Any], minimums: dict[str, float]) -> list[str]:
    """Human-readable failures; empty when every metric reaches its minimum."""
    problems = []
    for path, minimum in minimums.items():
        value: Any = values
        for part in path.split("."):
            value = value.get(part) if isinstance(value, dict) else None
        if not isinstance(value, int | float):
            problems.append(f"{path}: missing from the report (minimum {minimum})")
        elif value < minimum:
            problems.append(f"{path}: {value} is below the minimum {minimum}")
    return problems


def enforce(section: str, values: dict[str, Any]) -> int:
    """Print the outcome to stderr and return the process exit code."""
    problems = failures(values, thresholds(section))
    for problem in problems:
        print(f"GATE FAILED [{section}] {problem}", file=sys.stderr)
    if not problems:
        print(f"Gate passed [{section}]", file=sys.stderr)
    return 1 if problems else 0

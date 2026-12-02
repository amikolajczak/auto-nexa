"""The retrieval eval set must stay consistent with the knowledge base it labels."""

import json
from pathlib import Path

from app.rag.languages import KNOWLEDGE_LANGUAGES

BACKEND_DIR = Path(__file__).resolve().parents[1]
KNOWLEDGE_DIR = BACKEND_DIR.parent / "knowledge"
CASES = json.loads((BACKEND_DIR / "eval" / "retrieval_cases.json").read_text(encoding="utf-8"))["cases"]


def _section_count(name: str) -> int:
    text = (KNOWLEDGE_DIR / KNOWLEDGE_LANGUAGES[0] / name).read_text(encoding="utf-8")
    return sum(line.startswith("## ") for line in text.splitlines())


def test_case_ids_are_unique_and_languages_supported() -> None:
    ids = [case["id"] for case in CASES]

    assert len(ids) == len(set(ids))
    assert {case["lang"] for case in CASES} <= set(KNOWLEDGE_LANGUAGES)


def test_expected_sections_exist() -> None:
    for case in CASES:
        for name, index in case["expected"]:
            assert 1 <= index <= _section_count(name), f"{case['id']}: {name} has no section {index}"


def test_every_section_is_covered_in_every_language() -> None:
    covered = {(case["lang"], name, index) for case in CASES for name, index in case["expected"]}

    for lang in KNOWLEDGE_LANGUAGES:
        for path in (KNOWLEDGE_DIR / lang).glob("*.md"):
            for index in range(1, _section_count(path.name) + 1):
                assert (lang, path.name, index) in covered, f"no {lang} question targets {path.name} §{index}"

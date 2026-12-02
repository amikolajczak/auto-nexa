"""Languages of the knowledge base. Each one is a subdirectory of KNOWLEDGE_DIR (`pl/`, `en/`)."""

from typing import Literal, get_args

Language = Literal["pl", "en"]
KNOWLEDGE_LANGUAGES: tuple[Language, ...] = get_args(Language)
DEFAULT_LANGUAGE: Language = "pl"


def as_language(value: str | None) -> Language:
    """Narrow an arbitrary string (e.g. a UI language code) to a supported knowledge language."""
    for lang in KNOWLEDGE_LANGUAGES:
        if value == lang:
            return lang
    return DEFAULT_LANGUAGE

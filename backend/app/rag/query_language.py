"""Detect the language of a copilot question (see ADR 0005).

Two passes over the same langid model:
1. All ~97 languages: a confidently detected language other than Polish or English means
   the question is unsupported. This must come first, because a model restricted to
   pl/en confidently labels French as English.
2. Restricted to pl/en: decides between the supported languages.

Below the confidence threshold the result is "no signal" and callers fall back to the UI
language. Short texts such as "Audi A4 2015" or "VIN?" land there by design.

py3langid (4.6 MB, numpy only) was chosen over lingua, whose wheel is ~170 MB, for a task
that only needs to tell two languages apart and recognise "something else".
"""

from dataclasses import dataclass
from functools import cache

from py3langid.langid import MODEL_FILE, LanguageIdentifier

from app.rag.languages import KNOWLEDGE_LANGUAGES, Language, as_language

CONFIDENCE = 0.9
# Fewer words than this never count as an unsupported language: too little evidence.
MIN_WORDS_FOR_UNSUPPORTED = 3


@dataclass(frozen=True)
class QueryLanguage:
    language: Language | None  # confidently pl or en, else None
    unsupported: str | None = None  # ISO 639-1 code of a confidently detected other language


@cache
def _identifiers() -> tuple[LanguageIdentifier, LanguageIdentifier]:
    # Loaded lazily (model load takes ~0.3s) and kept as two instances, because
    # set_languages() mutates the identifier and classify() is called from many threads.
    every_language = LanguageIdentifier.from_model_file(MODEL_FILE, norm_probs=True)
    supported_only = LanguageIdentifier.from_model_file(MODEL_FILE, norm_probs=True)
    supported_only.set_languages(list(KNOWLEDGE_LANGUAGES))
    return every_language, supported_only


def detect_query_language(text: str) -> QueryLanguage:
    every_language, supported_only = _identifiers()

    top, top_probability = every_language.classify(text)
    if (
        top not in KNOWLEDGE_LANGUAGES
        and top_probability >= CONFIDENCE
        and len(text.split()) >= MIN_WORDS_FOR_UNSUPPORTED
    ):
        return QueryLanguage(language=None, unsupported=top)

    language, probability = supported_only.classify(text)
    return QueryLanguage(language=as_language(language) if probability >= CONFIDENCE else None)

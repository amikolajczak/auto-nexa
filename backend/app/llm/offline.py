"""CopilotModel without a language model: keyword and pattern heuristics.

Used when no Anthropic key is configured, so the demo runs fully offline. Good enough for the
README prompts and simple phrasings; the eval (eval/copilot.py) shows where it falls short.
"""

import re

from app.catalog.resolve import infer_make_model_from_text
from app.domain.enums import Fuel
from app.graphs.i18n_msgs import msg
from app.llm.contracts import ChatTurn, FilterExtraction, Intent, ListingFacts, TextSink

_SELL_KEYWORDS = ("sprzedam", "sprzedać", "selling", "sell ")
_BUY_KEYWORDS = ("kupię", "kupic", "buy", "szukam", "looking for")
_KNOWLEDGE_KEYWORDS = (
    "regulamin",
    "faq",
    "jak wystawi",
    "dokument",
    "polityk",
    "ile mam czasu",
    "how long",
    "policy",
    "how do i list",
)

_YEAR = re.compile(r"\b((?:19|20)\d{2})\b")
_MILEAGE = re.compile(r"(\d[\d\s]*)\s*(k|tys\.?)?\s*km")
_PRICE_CURRENCY = re.compile(r"(\d[\d\s]*)\s*(tys|k)?\s*(zł|pln|zl)\b")
_PRICE_PREPOSITION = re.compile(r"(?:za|cen[aą]|for)\s*(\d[\d\s]*)\s*(tys|k)?")
_PRICE_THOUSANDS = re.compile(r"(\d[\d\s]*)\s*(tys|k)\b(?!\s*km)")
_YEAR_MIN = re.compile(r"(?:od|from)\s+(20\d{2})")
_PRICE_MAX = re.compile(r"\b(?:do|under|max|up to|below)\s+(\d[\d\s]*)\s*(tys|k)?")


def _keyword_intent(text: str) -> Intent | None:
    lower = text.lower()
    if any(word in lower for word in _SELL_KEYWORDS):
        return Intent.SELL
    if any(word in lower for word in _BUY_KEYWORDS):
        return Intent.BUY
    if any(word in lower for word in _KNOWLEDGE_KEYWORDS):
        return Intent.KNOWLEDGE
    return None


def _number(digits: str, unit: str | None) -> int:
    value = int(digits.replace(" ", ""))
    return value * 1000 if unit else value


def _fuel(lower: str) -> Fuel | None:
    if "benzyn" in lower or "petrol" in lower or "gasoline" in lower:
        return Fuel.PETROL
    if "diesel" in lower or "olej" in lower:
        return Fuel.DIESEL
    return None


class OfflineCopilotModel:
    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        # Earlier *user* turns keep the intent of an ongoing conversation (a bare "Leon"
        # answering a sell question); assistant turns are excluded, they contain words like "buy".
        earlier = "\n".join(turn.content for turn in history if turn.role == "user")
        return _keyword_intent(message) or _keyword_intent(earlier) or Intent.OTHER

    async def extract_listing(
        self, message: str, history: list[ChatTurn], draft: dict[str, object], catalog_hint: str, lang: str
    ) -> ListingFacts:
        # Facts come from the current message only, so they cannot leak from earlier turns.
        lower = message.lower()
        facts: dict[str, object] = dict(infer_make_model_from_text(message, draft))
        facts["fuel"] = _fuel(lower)
        if year := _YEAR.search(lower):
            facts["year"] = int(year.group(1))
        if mileage := _MILEAGE.search(lower):
            facts["mileage"] = _number(mileage.group(1), mileage.group(2))
        price = _PRICE_CURRENCY.search(lower) or _PRICE_PREPOSITION.search(lower) or _PRICE_THOUSANDS.search(lower)
        if price:
            facts["price"] = _number(price.group(1), price.group(2))
        return ListingFacts.model_validate({key: value for key, value in facts.items() if value is not None})

    async def extract_filters(
        self, message: str, history: list[ChatTurn], catalog_hint: str, lang: str
    ) -> FilterExtraction:
        lower = message.lower()
        filters: dict[str, object] = {"fuel": _fuel(lower)}
        if year := _YEAR_MIN.search(lower):
            filters["year_min"] = int(year.group(1))
        if price := _PRICE_MAX.search(lower):
            filters["price_max"] = _number(price.group(1), price.group(2))
        return FilterExtraction.model_validate({key: value for key, value in filters.items() if value is not None})

    async def answer(self, question: str, passages: str, lang: str, on_text: TextSink | None = None) -> str:
        # Quote the best passage; "[1] Title — heading\ntext" -> text.
        first = passages.split("\n\n[2]", 1)[0]
        excerpt = first.split("\n", 1)[1] if "\n" in first else first
        text = msg(lang, "rag_offline", excerpt=excerpt.strip()[:400])
        if on_text is not None:
            await on_text(text)
        return text

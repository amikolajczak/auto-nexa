"""CopilotModel backed by Claude structured outputs (ADR 0009).

Every structured call goes through `messages.parse(output_format=Schema)`: the API constrains
generation to the schema and the SDK returns a validated Pydantic object, so no JSON is ever
scraped out of text. Stop reasons are checked before the result is used. Extraction calls use
the narrow stated-facts wire format (app.llm.stated_facts) to stay within the structured-output
schema limits, and every value is validated against the typed contract in code.

Prompt layout keeps user-controlled text out of instructions: instructions and the catalog
live in `system`; earlier turns are real conversation messages; the current draft and message
are wrapped in tags inside the final user message.
"""

import json
from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any, TypeVar

import anthropic
from pydantic import BaseModel

from app.core.logging import get_logger
from app.llm.contracts import (
    ChatTurn,
    FilterExtraction,
    Intent,
    IntentDecision,
    ListingFacts,
    LLMOutputError,
    LLMRefused,
    LLMUnavailable,
    TextSink,
)
from app.llm.stated_facts import field_glossary, to_model, wire_schema

logger = get_logger(__name__)
T = TypeVar("T", bound=BaseModel)

# Generous for these small schemas; hitting it means a malformed generation, not a long answer.
_STRUCTURED_MAX_TOKENS = 2048
_ANSWER_MAX_TOKENS = 1024
_HISTORY_TURNS = 8

_LANGUAGE = {"pl": "Polish", "en": "English"}

_CLASSIFY_SYSTEM = (
    "You route messages for the copilot of a used-car marketplace. "
    "Classify the latest user message, using earlier turns only to understand short replies "
    "(a bare model name or number usually answers the copilot's previous question)."
)
_LISTING_SYSTEM = (
    "You extract facts about a car the user is selling on a used-car marketplace. "
    "Return one fact per field the user actually stated in the latest message or earlier turns; "
    "omit every field they did not state. Never guess or fill in typical values. Use catalog spellings "
    "for make, model and generation when the user's words match one. Prices are in PLN: '19k' or "
    "'19 tys' means 19000."
)
_FILTERS_SYSTEM = (
    "You turn a buyer's description into search filters for a used-car marketplace. "
    "Return one fact per criterion the user stated; omit the rest. Use catalog spellings for make and model. "
    "Prices are in PLN: 'up to 100k' or 'do 100 tys' means price_max 100000; 'from 2020' means year_min 2020."
)
_ANSWER_SYSTEM = (
    "You answer questions about a used-car marketplace using only the numbered passages provided. "
    "Cite the passages you use as [n]. If the passages do not contain the answer, say so briefly. "
    "Reply in {language}, in plain text, in at most four sentences."
)


class AnthropicCopilotModel:
    def __init__(self, client: anthropic.AsyncAnthropic, model: str) -> None:
        self._client = client
        self._model = model

    # --- CopilotModel ---------------------------------------------------------------------

    async def classify(self, message: str, history: list[ChatTurn], lang: str) -> Intent:
        user = f"<message>\n{message}\n</message>"
        decision = await self._parse(_CLASSIFY_SYSTEM, history, user, IntentDecision)
        return decision.intent

    async def extract_listing(
        self, message: str, history: list[ChatTurn], draft: dict[str, object], catalog_hint: str, lang: str
    ) -> ListingFacts:
        known = {key: value for key, value in draft.items() if value not in (None, "", [])}
        user = (
            f"<current_draft>\n{json.dumps(known, ensure_ascii=False, sort_keys=True, default=str)}\n</current_draft>\n"
            f"<message>\n{message}\n</message>"
        )
        return await self._extract(_LISTING_SYSTEM, catalog_hint, history, user, ListingFacts)

    async def extract_filters(
        self, message: str, history: list[ChatTurn], catalog_hint: str, lang: str
    ) -> FilterExtraction:
        user = f"<message>\n{message}\n</message>"
        return await self._extract(_FILTERS_SYSTEM, catalog_hint, history, user, FilterExtraction)

    async def answer(self, question: str, passages: str, lang: str, on_text: TextSink | None = None) -> str:
        request = self._request(
            system=_ANSWER_SYSTEM.format(language=_LANGUAGE.get(lang, "Polish")),
            messages=[
                {"role": "user", "content": f"<passages>\n{passages}\n</passages>\n<question>\n{question}\n</question>"}
            ],
            max_tokens=_ANSWER_MAX_TOKENS,
        )
        with _mapped_errors():
            if on_text is None:
                response = await self._client.messages.create(**request)
            else:
                # Text reaches the caller as it is generated; the stop reason is only known at
                # the end, so a refusal or cut-off still raises after some text was sent.
                async with self._client.messages.stream(**request) as stream:
                    async for text in stream.text_stream:
                        await on_text(text)
                    response = await stream.get_final_message()
        self._finish(response)
        return "".join(block.text for block in response.content if block.type == "text").strip()

    # --- internals ------------------------------------------------------------------------

    async def _extract(
        self, instructions: str, catalog_hint: str, history: list[ChatTurn], user: str, target: type[T]
    ) -> T:
        """Extraction goes over the narrow stated-facts wire format (see stated_facts)."""
        system = (
            f"{instructions}\n\n<fields>\n{field_glossary(target)}\n</fields>\n\n<catalog>\n{catalog_hint}\n</catalog>"
        )
        return to_model(target, await self._parse(system, history, user, wire_schema(target)))

    async def _parse(self, system: str, history: list[ChatTurn], user: str, schema: type[T]) -> T:
        request = self._request(system=system, messages=_conversation(history, user), max_tokens=_STRUCTURED_MAX_TOKENS)
        with _mapped_errors():
            response = await self._client.messages.parse(**request, output_format=schema)
        self._finish(response)
        parsed = response.parsed_output
        if parsed is None:
            raise LLMOutputError(f"{schema.__name__}: no parsed output")
        return parsed

    def _request(self, *, system: str, **kwargs: Any) -> dict[str, Any]:
        return {
            "model": self._model,
            # Static instructions and catalog first, marked cacheable. Below the model's
            # minimum cacheable size nothing is cached and nothing extra is billed.
            "system": [{"type": "text", "text": system, "cache_control": {"type": "ephemeral"}}],
            **_reasoning(self._model),
            **kwargs,
        }

    def _finish(self, response: Any) -> None:
        """Log usage, then reject responses that must not be used."""
        usage = response.usage
        logger.info(
            "llm_call",
            model=self._model,
            stop_reason=response.stop_reason,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_creation_input_tokens=getattr(usage, "cache_creation_input_tokens", None),
            cache_read_input_tokens=getattr(usage, "cache_read_input_tokens", None),
        )
        if response.stop_reason == "refusal":
            raise LLMRefused("the model declined the request")
        if response.stop_reason == "max_tokens":
            raise LLMOutputError("the response was cut off at max_tokens")


@contextmanager
def _mapped_errors() -> Iterator[None]:
    """Translate SDK failures into the contract's errors; also covers errors mid-stream."""
    try:
        yield
    except anthropic.APIConnectionError as exc:  # includes APITimeoutError
        raise LLMUnavailable("connection to the model failed") from exc
    except anthropic.RateLimitError as exc:
        raise LLMUnavailable("rate limited", _retry_after(exc, 30)) from exc
    except (anthropic.InternalServerError, anthropic.OverloadedError, anthropic.ServiceUnavailableError) as exc:
        raise LLMUnavailable("model service unavailable", _retry_after(exc, 30)) from exc
    except (
        anthropic.PaymentRequiredError,
        anthropic.EnforcedSpendLimitReachedError,
        anthropic.ContractSpendLimitReachedError,
    ) as exc:
        raise LLMUnavailable("model spending limit reached", 3600) from exc
    # Anything else (400, 401, 403, 404) is a bug or misconfiguration on our side: let it raise.


def _conversation(history: list[ChatTurn], user: str) -> list[dict[str, str]]:
    """Recent turns plus the new user message, alternating roles and starting with a user turn."""
    turns = [turn for turn in history[-_HISTORY_TURNS:] if turn.content.strip()]
    while turns and turns[0].role != "user":
        turns.pop(0)
    messages: list[dict[str, str]] = []
    for role, content in [*((t.role, t.content) for t in turns), ("user", user)]:
        if messages and messages[-1]["role"] == role:
            messages[-1]["content"] += f"\n\n{content}"
        else:
            messages.append({"role": role, "content": content})
    return messages


def _reasoning(model: str) -> dict[str, Any]:
    """Cheapest settings that suit short extraction tasks.

    Haiku 5.5 allows thinking to be disabled (at effort high or below); these tasks do not need
    it. Opus 5.5 rejects disabled thinking, so there only the effort is lowered.
    """
    if model.startswith("claude-haiku"):
        return {"thinking": {"type": "disabled"}, "output_config": {"effort": "low"}}
    return {"output_config": {"effort": "low"}}


def _retry_after(exc: anthropic.APIStatusError, default: int) -> int:
    value = exc.response.headers.get("retry-after") if exc.response is not None else None
    try:
        return max(1, int(float(value))) if value else default
    except ValueError:
        return default

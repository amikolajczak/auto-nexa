import json
import re
from functools import cache
from typing import Any

from anthropic import Anthropic

from app.core.config import get_settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@cache
def get_anthropic() -> Anthropic | None:
    """One client per process (connection pooling); None when no key is configured."""
    settings = get_settings()
    if not settings.anthropic_api_key:
        return None
    return Anthropic(
        api_key=settings.anthropic_api_key,
        timeout=settings.anthropic_timeout_seconds,
        max_retries=settings.anthropic_max_retries,
    )


def _strip_code_fence(text: str) -> str:
    raw = text.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:].strip()
    return raw


def _parse_json_object(text: str) -> dict[str, Any] | None:
    raw = _strip_code_fence(text)
    if not raw:
        return None
    try:
        data = json.loads(raw)
        return data if isinstance(data, dict) else {"answer": data, "assistant_message": str(data)}
    except json.JSONDecodeError:
        pass
    match = re.search(r"\{[\s\S]*\}", raw)
    if match:
        try:
            data = json.loads(match.group(0))
            if isinstance(data, dict):
                return data
        except json.JSONDecodeError:
            pass
    return None


def user_facing_text(payload: Any) -> str:
    """Pull plain assistant text out of a Claude payload (never return raw JSON blobs)."""
    if payload is None:
        return ""
    if isinstance(payload, str):
        text = payload.strip()
        if not text:
            return ""
        parsed = _parse_json_object(text)
        if parsed is not None:
            return user_facing_text(parsed)
        # Broken JSON that still embeds assistant_message / answer
        for key in ("answer", "assistant_message"):
            m = re.search(
                rf'"{key}"\s*:\s*"(.*?)"\s*,\s*"(?:listing_draft|missing_fields|filters|cited|intent)"',
                text,
                flags=re.S,
            )
            if m:
                try:
                    return json.loads(f'"{m.group(1)}"')
                except json.JSONDecodeError:
                    return m.group(1).replace("\\n", "\n").replace('\\"', '"')
        if text.startswith("{") and ("intent" in text or "assistant_message" in text):
            return ""
        return text
    if isinstance(payload, dict):
        for key in ("answer", "assistant_message", "message", "content"):
            val = payload.get(key)
            if val is None or val == "":
                continue
            if isinstance(val, (dict, list)):
                nested = user_facing_text(val)
                if nested:
                    return nested
                continue
            text = user_facing_text(str(val))
            if text:
                return text
        return ""
    return str(payload).strip()


def claude_text(
    system: str,
    user: str,
    *,
    lang: str = "pl",
    max_tokens: int = 1024,
) -> str:
    """Plain-text Claude call (for RAG answers — avoids JSON-in-message bugs)."""
    client = get_anthropic()
    settings = get_settings()
    if client is None:
        from app.graphs.i18n_msgs import msg

        return msg(lang, "rag_offline", excerpt=user[:400])

    try:
        message = client.messages.create(
            model=settings.copilot_model,
            max_tokens=max_tokens,
            system=system,
            messages=[{"role": "user", "content": user}],
        )
    except Exception:
        logger.exception("claude_api_error")
        from app.graphs.i18n_msgs import msg

        return msg(lang, "claude_error")

    text = "".join(block.text for block in message.content if hasattr(block, "text")).strip()
    # If the model still returns JSON, unwrap to the human-readable field.
    return user_facing_text(text) or text


def claude_json(
    system: str,
    user: str,
    schema_hint: str | None = None,
    *,
    lang: str = "pl",
) -> dict[str, Any]:
    """Call Claude and parse a JSON object from the response. Falls back to heuristic stub without API key."""
    client = get_anthropic()
    settings = get_settings()
    if client is None:
        logger.warning("claude_stub", reason="missing_api_key")
        return stub_response(user, lang=lang)

    prompt = user
    if schema_hint:
        prompt = f"{user}\n\nReturn ONLY valid JSON matching: {schema_hint}"

    try:
        message = client.messages.create(
            model=settings.copilot_model,
            max_tokens=1024,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception:
        logger.exception("claude_api_error")
        from app.graphs.i18n_msgs import msg

        return {
            "intent": "other",
            "assistant_message": msg(lang, "claude_error"),
            "answer": msg(lang, "claude_error"),
            "listing_draft": None,
            "missing_fields": [],
            "filters": None,
            "sources": [],
        }

    text = "".join(block.text for block in message.content if hasattr(block, "text"))
    parsed = _parse_json_object(text)
    if parsed is not None:
        # Normalize nested / stringified assistant fields
        face = user_facing_text(parsed)
        if face and not isinstance(parsed.get("assistant_message"), str):
            parsed["assistant_message"] = face
        if face and "answer" in parsed and not isinstance(parsed.get("answer"), str):
            parsed["answer"] = face
        return parsed

    logger.warning("claude_json_fallback", preview=text[:200])
    face = user_facing_text(text) or text.strip()
    if not face:
        face = stub_response(user, lang=lang)["assistant_message"]
    return {
        "intent": "other",
        "assistant_message": face,
        "answer": face,
        "listing_draft": None,
        "missing_fields": [],
        "filters": None,
        "sources": [],
    }


_SELL_KEYWORDS = ("sprzedam", "sprzedać", "selling", "sell ")
_BUY_KEYWORDS = ("kupię", "kupic", "buy", "szukam", "looking for")
_RAG_KEYWORDS = (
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


def _detect_intent(text: str) -> str | None:
    lower = text.lower()
    if any(w in lower for w in _SELL_KEYWORDS):
        return "sell_listing"
    if any(w in lower for w in _BUY_KEYWORDS):
        return "buy_search"
    if any(w in lower for w in _RAG_KEYWORDS):
        return "knowledge_rag"
    return None


def stub_response(user: str, lang: str = "pl", *, context: str = "") -> dict[str, Any]:
    """Keyword heuristics used when no Anthropic key is configured.

    `user` must be the user's own message, never the full LLM prompt: the prompt embeds the
    catalog hint (every make and fuel type), which would match the keywords below.
    `context` (earlier user messages) is used only to keep the intent of an ongoing
    conversation, e.g. a bare "Leon" answering a sell question. Fields are extracted from
    `user` alone so they cannot leak from earlier turns.
    """
    from app.graphs.i18n_msgs import format_field_list, msg

    lower = user.lower()
    intent = _detect_intent(user) or _detect_intent(context)
    if intent == "sell_listing":
        from app.catalog.resolve import infer_make_model_from_text, normalize_draft_dict

        draft: dict[str, Any] = {
            "make": None,
            "model": None,
            "year": None,
            "mileage": None,
            "fuel": None,
            "price": None,
            "vin": None,
        }
        draft.update(infer_make_model_from_text(user, draft))
        draft = normalize_draft_dict(draft)
        if "diesel" in lower or "olej" in lower:
            draft["fuel"] = "diesel"
        if "benzyn" in lower or "petrol" in lower or "gasoline" in lower:
            draft["fuel"] = "petrol"
        import re

        year = re.search(r"\b((?:19|20)\d{2})\b", lower)
        if year:
            draft["year"] = int(year.group(1))
        # 299k km / 180 tys km / 180000 km
        km = re.search(r"(\d[\d\s]*)\s*(k|tys\.?)?\s*km", lower)
        if km:
            raw = km.group(1).replace(" ", "")
            val = int(raw)
            if km.group(2):
                val *= 1000
            draft["mileage"] = val
        price = re.search(r"(\d[\d\s]*)\s*(tys|k)?\s*(zł|pln|zl)\b", lower)
        if not price:
            price = re.search(r"(?:za|cen[aą]|for)\s*(\d[\d\s]*)\s*(tys|k)?", lower)
        if not price:
            price = re.search(r"(\d[\d\s]*)\s*(tys|k)\b(?!\s*km)", lower)
        if price:
            raw = price.group(1).replace(" ", "")
            val = int(raw)
            unit = price.group(2) if price.lastindex and price.lastindex >= 2 else None
            if unit in ("tys", "k"):
                val *= 1000
            draft["price"] = val
        missing = [
            k
            for k, v in draft.items()
            if v is None and k in ("make", "model", "year", "mileage", "fuel", "price", "vin")
        ]
        assistant = (
            msg(lang, "sell_stub_missing", fields=format_field_list(lang, missing))
            if missing
            else msg(lang, "sell_stub_ready")
        )
        return {
            "intent": "sell_listing",
            "assistant_message": assistant,
            "listing_draft": draft,
            "missing_fields": missing,
            "filters": None,
            "sources": [],
        }
    if intent == "buy_search":
        filters: dict[str, Any] = {}
        import re

        if "benzyn" in lower or "petrol" in lower:
            filters["fuel"] = "petrol"
        if "diesel" in lower:
            filters["fuel"] = "diesel"
        ym = re.search(r"(?:od|from)\s+(20\d{2})", lower)
        if ym:
            filters["year_min"] = int(ym.group(1))
        pm = re.search(r"\b(?:do|under|max|up to|below)\s+(\d[\d\s]*)\s*(tys|k)?", lower)
        if pm:
            val = int(pm.group(1).replace(" ", ""))
            if pm.group(2):
                val *= 1000
            filters["price_max"] = val
        return {
            "intent": "buy_search",
            "assistant_message": msg(lang, "buy_stub"),
            "listing_draft": None,
            "missing_fields": [],
            "filters": filters,
            "sources": [],
        }
    if intent == "knowledge_rag":
        return {
            "intent": "knowledge_rag",
            "assistant_message": msg(lang, "rag_searching"),
            "listing_draft": None,
            "missing_fields": [],
            "filters": None,
            "sources": [],
            "_rag": True,
        }
    return {
        "intent": "other",
        "assistant_message": msg(lang, "other_stub"),
        "listing_draft": None,
        "missing_fields": [],
        "filters": None,
        "sources": [],
    }

from typing import Any

from app.graphs.i18n_msgs import msg
from app.graphs.state import CopilotState
from app.rag.languages import Language, as_language
from app.rag.query_language import detect_query_language


def detect_language(state: CopilotState) -> dict[str, Any]:
    detected = detect_query_language(state["message"])
    return {"query_language": detected.language, "unsupported_language": detected.unsupported}


def answer_language(state: CopilotState) -> Language:
    """Language of knowledge-base answers: the question's language if detected, else the UI's."""
    return as_language(state.get("query_language") or state.get("lang"))


def emit_unsupported_language(state: CopilotState) -> dict[str, Any]:
    return {
        "intent": "other",
        "assistant_message": msg(state.get("lang"), "unsupported_language"),
        "listing_draft": None,
        "filters": None,
        "missing_fields": [],
        "sources": [],
    }

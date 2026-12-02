from typing import Any

from sqlalchemy.orm import Session

from app.graphs.i18n_msgs import language_instruction, msg
from app.graphs.nodes.language import answer_language
from app.graphs.state import CopilotState
from app.llm.claude_client import claude_text, get_anthropic
from app.rag.embeddings import relevance_threshold
from app.rag.retrieve import build_context, chunks_to_sources, retrieve_chunks


def retrieve_node(state: CopilotState, db: Session) -> dict[str, Any]:
    language = answer_language(state)
    rows = retrieve_chunks(db, state["message"], language=language, top_k=4)
    # Drop matches too far from the question; with nothing left, generate_node answers
    # "not in the knowledge base" instead of quoting an unrelated section.
    threshold = relevance_threshold()
    if threshold is not None:
        rows = [row for row in rows if row.distance <= threshold]
    sources = chunks_to_sources(rows)
    context = build_context(rows)
    return {"sources": sources, "rag_context": context, "answer_language": language}


def generate_node(state: CopilotState) -> dict[str, Any]:
    lang = answer_language(state)
    context = state.get("rag_context") or ""
    if not context.strip():
        return {
            "assistant_message": msg(lang, "rag_empty"),
            "intent": "knowledge_rag",
        }

    if get_anthropic() is None:
        sources = state.get("sources") or []
        excerpt = sources[0].excerpt if sources else context[:400]
        return {
            "intent": "knowledge_rag",
            "assistant_message": msg(lang, "rag_offline", excerpt=excerpt),
            "listing_draft": None,
            "filters": None,
            "missing_fields": [],
        }

    system = (
        "Answer using ONLY the provided context. Cite sources as [n] where useful. "
        "If context is insufficient, say you do not know. "
        "Reply with plain text only — no JSON, no code fences, no metadata keys. "
        f"{language_instruction(lang)}"
    )
    user = f"Question: {state['message']}\n\nContext:\n{context}"
    answer = claude_text(system, user, lang=lang)
    if not answer.strip():
        answer = msg(lang, "rag_empty")
    return {
        "intent": "knowledge_rag",
        "assistant_message": answer,
        "listing_draft": None,
        "filters": None,
        "missing_fields": [],
    }


def validate_citations(state: CopilotState) -> dict[str, Any]:
    lang = answer_language(state)
    sources = state.get("sources") or []
    message = state.get("assistant_message") or ""
    if not sources:
        return {}
    if "[" not in message and get_anthropic() is not None:
        titles = ", ".join(s.title for s in sources[:2])
        message = f"{message}\n\n{msg(lang, 'rag_sources', titles=titles)}"
        return {"assistant_message": message}
    return {}

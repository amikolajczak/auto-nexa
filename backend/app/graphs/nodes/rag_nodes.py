import re
from typing import Any

from langchain_core.runnables import RunnableConfig
from sqlalchemy.orm import Session

from app.core.logging import get_logger
from app.graphs.i18n_msgs import msg
from app.graphs.nodes.language import answer_language
from app.graphs.nodes.route import model_from
from app.graphs.state import CopilotState
from app.llm.contracts import Intent, TextSink
from app.rag.embeddings import relevance_threshold
from app.rag.retrieve import build_context, chunks_to_sources, retrieve_chunks

logger = get_logger(__name__)

_CITATION = re.compile(r"\[(\d+)\]")
_SPACE_BEFORE_PUNCTUATION = re.compile(r"[ \t]+([.,;:!?])")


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


async def generate_node(state: CopilotState, config: RunnableConfig) -> dict[str, Any]:
    lang = answer_language(state)
    context = state.get("rag_context") or ""
    if not context.strip():
        return {"intent": Intent.KNOWLEDGE, "assistant_message": msg(lang, "rag_empty")}
    # A streaming caller puts a text sink in the run config; validate_citations still runs on
    # the complete answer, and the final event carries the validated text (ADR 0011).
    on_text: TextSink | None = config["configurable"].get("on_text")
    answer = await model_from(config).answer(state["message"], context, lang, on_text=on_text)
    return {"intent": Intent.KNOWLEDGE, "assistant_message": answer or msg(lang, "rag_empty")}


def validate_citations(state: CopilotState) -> dict[str, Any]:
    """Keep the answer's [n] markers honest and return only the sources it actually cites.

    Numbers refer to the context passages (SourceRef.ref). A number with no matching passage
    is a fabricated citation: it is removed from the text and logged. When the answer cites
    nothing, every passage it was given stays listed, since any of them may have been used.
    """
    sources = state.get("sources") or []
    message = state.get("assistant_message") or ""
    if not sources:
        return {}
    available = {source.ref for source in sources}
    cited = {int(number) for number in _CITATION.findall(message)}
    fabricated = cited - available
    if fabricated:
        logger.warning("fabricated_citations", numbers=sorted(fabricated), available=len(sources))
        message = _CITATION.sub(lambda m: m.group(0) if int(m.group(1)) in available else "", message)
        message = _SPACE_BEFORE_PUNCTUATION.sub(r"\1", message).strip()
    valid = cited & available
    kept = [source for source in sources if source.ref in valid] if valid else sources
    return {"assistant_message": message, "sources": kept}

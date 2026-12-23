"""The copilot graph: language check -> intent -> one branch per intent (ADR 0009)."""

import asyncio
from functools import cache
from typing import Any, Literal

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.orm import Session

from app.graphs.nodes.language import detect_language, emit_unsupported_language
from app.graphs.nodes.rag_nodes import generate_node, retrieve_node, validate_citations
from app.graphs.nodes.route import buy, classify_intent, other, sell
from app.graphs.state import CopilotState
from app.llm.contracts import CopilotModel, Intent, TextSink
from app.llm.factory import get_copilot_model

_BRANCH = {Intent.SELL: "sell", Intent.BUY: "buy", Intent.KNOWLEDGE: "retrieve", Intent.OTHER: "other"}


def _branch(state: CopilotState) -> str:
    return _BRANCH[state["intent"]]


def _language_branch(state: CopilotState) -> Literal["unsupported", "supported"]:
    return "unsupported" if state.get("unsupported_language") else "supported"


def build_copilot_graph() -> CompiledStateGraph:
    graph = StateGraph(CopilotState)
    graph.add_node("detect_language", detect_language)
    graph.add_node("reject_language", emit_unsupported_language)
    graph.add_node("classify", classify_intent)
    graph.add_node("sell", sell)
    graph.add_node("buy", buy)
    graph.add_node("other", other)

    async def retrieve(state: CopilotState, config: RunnableConfig) -> dict[str, Any]:
        # Embedding the question (CPU) and the vector query (blocking driver) run in a worker
        # thread so the event loop keeps serving other requests meanwhile.
        return await asyncio.to_thread(retrieve_node, state, config["configurable"]["db"])

    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate_node)
    graph.add_node("validate", validate_citations)

    graph.set_entry_point("detect_language")
    graph.add_conditional_edges(
        "detect_language", _language_branch, {"unsupported": "reject_language", "supported": "classify"}
    )
    graph.add_conditional_edges("classify", _branch, {name: name for name in _BRANCH.values()})
    for terminal in ("reject_language", "sell", "buy", "other", "validate"):
        graph.add_edge(terminal, END)
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "validate")
    return graph.compile()


@cache
def copilot_graph() -> CompiledStateGraph:
    """The compiled graph, built once per process; it holds no request state."""
    return build_copilot_graph()


async def run_copilot(
    db: Session, state: CopilotState, model: CopilotModel | None = None, on_text: TextSink | None = None
) -> CopilotState:
    """Run one turn. Request-scoped dependencies travel in the run config: the DB session, the
    model, and for streaming callers a sink that receives the knowledge-base answer as it is written.
    """
    configurable = {"db": db, "model": model or get_copilot_model(), "on_text": on_text}
    return await copilot_graph().ainvoke(state, config={"configurable": configurable})  # type: ignore[return-value]

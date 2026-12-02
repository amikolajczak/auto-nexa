from functools import cache
from typing import Any, Literal

from langchain_core.runnables import RunnableConfig
from langgraph.graph import END, StateGraph
from langgraph.graph.state import CompiledStateGraph
from sqlalchemy.orm import Session

from app.graphs.nodes.language import detect_language, emit_unsupported_language
from app.graphs.nodes.rag_nodes import generate_node, retrieve_node, validate_citations
from app.graphs.nodes.route import emit_buy, emit_other, emit_sell, route_intent
from app.graphs.state import CopilotState


def _branch(state: CopilotState) -> Literal["sell", "buy", "rag", "other"]:
    intent = state.get("intent") or "other"
    if intent == "sell_listing":
        return "sell"
    if intent == "buy_search":
        return "buy"
    if intent == "knowledge_rag":
        return "rag"
    return "other"


def _language_branch(state: CopilotState) -> Literal["unsupported", "supported"]:
    return "unsupported" if state.get("unsupported_language") else "supported"


def build_copilot_graph() -> CompiledStateGraph:
    graph = StateGraph(CopilotState)
    graph.add_node("detect_language", detect_language)
    graph.add_node("reject_language", emit_unsupported_language)
    graph.add_node("route_intent", route_intent)
    graph.add_node("sell", emit_sell)
    graph.add_node("buy", emit_buy)
    graph.add_node("other", emit_other)

    def retrieve(state: CopilotState, config: RunnableConfig) -> dict[str, Any]:
        # Request-scoped dependencies travel in the run config, so one compiled graph serves
        # every request (and can later take a checkpointer).
        return retrieve_node(state, config["configurable"]["db"])

    graph.add_node("retrieve", retrieve)
    graph.add_node("generate", generate_node)
    graph.add_node("validate", validate_citations)

    graph.set_entry_point("detect_language")
    graph.add_conditional_edges(
        "detect_language",
        _language_branch,
        {"unsupported": "reject_language", "supported": "route_intent"},
    )
    graph.add_edge("reject_language", END)
    graph.add_conditional_edges(
        "route_intent",
        _branch,
        {"sell": "sell", "buy": "buy", "rag": "retrieve", "other": "other"},
    )
    graph.add_edge("sell", END)
    graph.add_edge("buy", END)
    graph.add_edge("other", END)
    graph.add_edge("retrieve", "generate")
    graph.add_edge("generate", "validate")
    graph.add_edge("validate", END)
    return graph.compile()


@cache
def copilot_graph() -> CompiledStateGraph:
    """The compiled graph, built once per process; it holds no request state."""
    return build_copilot_graph()


def run_copilot(db: Session, state: CopilotState) -> CopilotState:
    return copilot_graph().invoke(state, config={"configurable": {"db": db}})  # type: ignore[return-value]

"""LangGraph pipeline for one generate request:

  generate -> (direct answer: END) | (chart code: execute)
  execute -> (success: insight -> END) | (repair -> execute) | (fallback -> END)

DataFrames live directly in the graph state (no checkpointer is configured, so
nothing here is serialized/persisted — state is plain in-memory Python objects
for the lifetime of a single `.stream()` call).
"""
from __future__ import annotations

from typing import Any, TypedDict

import pandas as pd
from langgraph.graph import END, StateGraph

from ..llm.base import LLMError, LLMProvider
from . import codegen
from .executor import ExecutionError, execute_code
from .fallback import static_fallback

MAX_ATTEMPTS = 2  # one initial execution + one repair-and-retry


class GraphState(TypedDict, total=False):
    profile: dict[str, Any]
    active_sheet: str
    request: str
    sheets: dict[str, pd.DataFrame]
    code: str
    attempt: int
    figure_json: str | None
    exec_error: str | None  # short message, for logs
    exec_tb: str | None  # full traceback, fed back into repair prompt
    fallback_image: str | None
    llm_error: str | None
    direct_answer: str | None  # set when the request didn't need a chart
    insight_text: str | None  # narrative generated from the real chart data


def build_graph(provider: LLMProvider):
    def node_generate(state: GraphState) -> dict[str, Any]:
        try:
            response = codegen.generate_code(
                provider, state["profile"], state["active_sheet"], state["request"]
            )
        except LLMError as exc:
            return {"llm_error": str(exc)}
        if response.kind == "answer":
            return {"direct_answer": response.text}
        return {"code": response.text}

    def node_execute(state: GraphState) -> dict[str, Any]:
        df = state["sheets"][state["active_sheet"]]
        attempt = state.get("attempt", 0) + 1
        try:
            result = execute_code(state["code"], df, state["sheets"])
            return {"figure_json": result.figure_json, "attempt": attempt}
        except ExecutionError as exc:
            return {"exec_error": str(exc), "exec_tb": exc.tb, "attempt": attempt}

    def node_repair(state: GraphState) -> dict[str, Any]:
        try:
            fixed = codegen.repair_code(
                provider,
                state["profile"],
                state["active_sheet"],
                state["request"],
                state["code"],
                state.get("exec_tb") or "",
            )
            return {"code": fixed}
        except LLMError as exc:
            return {"llm_error": str(exc)}

    def node_fallback(state: GraphState) -> dict[str, Any]:
        df = state["sheets"][state["active_sheet"]]
        return {"fallback_image": static_fallback(df)}

    def node_insight(state: GraphState) -> dict[str, Any]:
        try:
            text = codegen.generate_insight(provider, state["request"], state["figure_json"])
            return {"insight_text": text}
        except LLMError:
            # Insight is a bonus, not the point of the turn — a failure here
            # shouldn't take down an otherwise-successful chart.
            return {"insight_text": None}

    def route_after_generate(state: GraphState) -> str:
        if state.get("llm_error") or state.get("direct_answer"):
            return END
        return "execute"

    def route_after_execute(state: GraphState) -> str:
        if state.get("figure_json"):
            return "insight"
        if state.get("attempt", 0) < MAX_ATTEMPTS:
            return "repair"
        return "fallback"

    def route_after_repair(state: GraphState) -> str:
        return END if state.get("llm_error") else "execute"

    graph = StateGraph(GraphState)
    graph.add_node("generate", node_generate)
    graph.add_node("execute", node_execute)
    graph.add_node("repair", node_repair)
    graph.add_node("fallback", node_fallback)
    graph.add_node("insight", node_insight)

    graph.set_entry_point("generate")
    graph.add_conditional_edges("generate", route_after_generate, {"execute": "execute", END: END})
    graph.add_conditional_edges(
        "execute",
        route_after_execute,
        {"insight": "insight", "repair": "repair", "fallback": "fallback"},
    )
    graph.add_conditional_edges("repair", route_after_repair, {"execute": "execute", END: END})
    graph.add_edge("fallback", END)
    graph.add_edge("insight", END)

    return graph.compile()

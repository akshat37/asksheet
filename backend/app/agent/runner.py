"""Drive the LangGraph pipeline for one generate request and translate each
node's output into NDJSON events (see app/events.py for the wire contract).
"""
from __future__ import annotations

from typing import Any, Iterator

import pandas as pd

from .. import events
from ..llm.base import LLMProvider
from .graph import GraphState, build_graph


def run_generation(
    provider: LLMProvider,
    profile: Any,
    active_sheet: str,
    request: str,
    sheets: dict[str, pd.DataFrame],
) -> Iterator[str]:
    yield events.log("Generating visualization code...")

    graph = build_graph(provider)
    initial: GraphState = {
        "profile": profile,
        "active_sheet": active_sheet,
        "request": request,
        "sheets": sheets,
        "attempt": 0,
    }

    for step in graph.stream(initial, stream_mode="updates"):
        for node_name, update in step.items():
            yield from _translate(node_name, update)

    yield events.done()


def _translate(node_name: str, update: dict[str, Any]) -> Iterator[str]:
    if node_name == "generate":
        if update.get("llm_error"):
            yield events.error(update["llm_error"])
        elif update.get("direct_answer"):
            yield events.answer(update["direct_answer"])
        else:
            yield events.code(update["code"])
        return

    if node_name == "execute":
        if update.get("figure_json"):
            suffix = " (after repair)" if update.get("attempt", 0) > 1 else ""
            yield events.log(f"Rendering interactive chart{suffix}.")
            yield events.result_plotly(update["figure_json"])
        elif update.get("attempt", 0) < 2:
            yield events.log(
                f"Execution failed: {update.get('exec_error')}. Attempting one repair..."
            )
        else:
            yield events.log(
                f"Repair still failed: {update.get('exec_error')}. "
                "Falling back to static image."
            )
        return

    if node_name == "repair":
        if update.get("llm_error"):
            yield events.error(f"Repair request failed: {update['llm_error']}")
        else:
            yield events.code(update["code"])
        return

    if node_name == "fallback":
        if update.get("fallback_image"):
            yield events.result_image(update["fallback_image"])
        else:
            yield events.error("Could not produce a visualization for this request.")
        return

    if node_name == "insight":
        if update.get("insight_text"):
            yield events.log("Generating business insight...")
            yield events.insight(update["insight_text"])
        return

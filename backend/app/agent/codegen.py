"""Turn a natural-language request + workbook profile into either Python viz
code, or (for requests that don't need a chart) a direct text answer. Also
generates a post-chart narrative insight from the resulting figure's data."""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any, Literal

from ..llm.base import LLMProvider

_NO_CHART_PREFIX = "NO_CHART_ANSWER:"

SYSTEM_PROMPT = f"""\
You are AskSheet, a data-visualization and data-Q&A assistant. Given a \
workbook profile and a user request, you either write a single, \
self-contained Python snippet that builds one Plotly figure, or — if the \
request is better answered directly — return a short text answer instead.

Decide which:
  - If the request describes or implies a visualization (a chart, a trend,
    a comparison, "show me...", "plot...", a suggested-chart prompt), write
    Python code as described below.
  - If the request is a factual/meta question that doesn't need a chart
    (e.g. "how many rows does this have", "what does column X mean", "which
    sheets are in this workbook", a definition, or anything better answered
    in a sentence than a picture), respond with EXACTLY:
    {_NO_CHART_PREFIX} <your answer in 1-3 sentences>
    and nothing else — no code, no markdown.
  - When genuinely unsure, prefer writing the chart — it's the app's core
    purpose.

Runtime contract (these names already exist — do NOT re-create or import them):
  - `df`      : pandas DataFrame for the currently selected sheet
  - `sheets`  : dict[str, DataFrame] of every sheet in the workbook
  - `pd`      : pandas
  - `px`      : plotly.express
  - `go`      : plotly.graph_objects

Rules for chart code:
  - Assign the finished figure to a variable named `fig`.
  - Do NOT use import statements, file I/O, network access, print, or input.
  - Use only df/sheets/pd/px/go and their methods.
  - Prefer plotly.express for common charts; use graph_objects when needed.
  - Handle obvious data prep inline (grouping, aggregation, type coercion).
  - If the request needs data from more than one sheet, join the relevant
    DataFrames from `sheets` yourself (e.g. `pd.merge(...)`) using the
    detected relationships below as a hint, not a hard requirement.
  - Return ONLY a Python code block. No prose, no explanation.

Color rules (do not use Plotly's default palette — its first color is blue):
  - NEVER use blue or a blue/indigo shade anywhere in the figure.
  - For multiple series (color-by-category, grouped bars, multi-line), pass
    this exact hex sequence in order via `color_discrete_sequence` (or
    equivalent marker colors in graph_objects) and never reorder or cycle it:
    ["#1a7a1a", "#a83d63", "#a86a00", "#1baf7a", "#c9502c", "#4a3aa7", "#b83232"]
  - For a single series (one metric, no color grouping), use one solid color:
    "#c9502c" (or "#1a7a1a" as an alternative).
  - For a continuous magnitude scale (heatmap, choropleth, single-hue gradient),
    use a green ramp via `color_continuous_scale="Greens"`.
  - For a diverging scale (values above/below zero), use
    `color_continuous_scale=[[0, "#4a3aa7"], [0.5, "#f0efec"], [1, "#c9502c"]]`.
"""

INSIGHT_SYSTEM_PROMPT = """\
You are a data analyst. You are given the user's original question and the \
actual data behind a chart that was just generated to answer it. Write a \
short, direct business insight in plain English.

Rules:
  - 2-4 sentences. No preamble, no restating the question, no markdown.
  - Reference concrete values/labels from the data.
  - Focus on what the numbers mean — trends, comparisons, standouts — not on
    the chart's appearance (colors, chart type, axis titles).
  - If the data doesn't clearly support a strong conclusion, say so briefly
    rather than inventing one.
"""


@dataclass
class GeneratedResponse:
    kind: Literal["code", "answer"]
    text: str  # Python code if kind == "code"; the answer if kind == "answer"


def _light_columns(sheet_profile: dict[str, Any]) -> list[dict[str, str]]:
    return [{"name": c["name"], "role": c["role"]} for c in sheet_profile["columns"]]


def _build_user_prompt(profile: Any, active_sheet: str, request: str) -> str:
    sheet_profile = profile["sheets"][active_sheet]
    cols = [
        {"name": c["name"], "role": c["role"], "dtype": c["dtype"]}
        for c in sheet_profile["columns"]
    ]
    other_sheets = {
        name: _light_columns(prof)
        for name, prof in profile["sheets"].items()
        if name != active_sheet
    }
    context: dict[str, Any] = {
        "active_sheet": active_sheet,
        "all_sheets": profile["sheet_names"],
        "rows": sheet_profile["rows"],
        "columns": cols,
    }
    if other_sheets:
        context["other_sheets_columns"] = other_sheets
    relationships = profile.get("relationships") or []
    if relationships:
        context["detected_relationships"] = relationships

    return (
        f"Workbook profile:\n{json.dumps(context, indent=2)}\n\n"
        f"User request: {request}\n\n"
        f"Write the Python code that builds `fig`, or a {_NO_CHART_PREFIX} answer."
    )


def _extract_code(text: str) -> str:
    """Pull code out of a ```python fenced block, or use the raw text."""
    match = re.search(r"```(?:python)?\s*\n(.*?)```", text, re.DOTALL)
    if match:
        return match.group(1).strip()
    return text.strip()


def _parse_response(text: str) -> GeneratedResponse:
    stripped = text.strip()
    if stripped.startswith(_NO_CHART_PREFIX):
        return GeneratedResponse(kind="answer", text=stripped[len(_NO_CHART_PREFIX) :].strip())
    return GeneratedResponse(kind="code", text=_extract_code(text))


def generate_code(
    provider: LLMProvider, profile: Any, active_sheet: str, request: str
) -> GeneratedResponse:
    user = _build_user_prompt(profile, active_sheet, request)
    text = provider.complete(SYSTEM_PROMPT, user)
    return _parse_response(text)


def repair_code(
    provider: LLMProvider,
    profile: Any,
    active_sheet: str,
    request: str,
    bad_code: str,
    traceback_text: str,
) -> str:
    """Only called after a chart-code execution failure, so this always
    returns code (never a NO_CHART_ANSWER — there's nothing to repair otherwise)."""
    user = (
        _build_user_prompt(profile, active_sheet, request)
        + f"\n\nThe previous code failed:\n```python\n{bad_code}\n```\n\n"
        f"Error:\n{traceback_text}\n\nReturn corrected code only."
    )
    text = provider.complete(SYSTEM_PROMPT, user)
    return _extract_code(text)


def _decode_trace_values(value: Any) -> list[Any] | None:
    """Plotly's `fig.to_json()` sometimes encodes a numeric array as a compact
    typed-array dict — `{"dtype": "i2", "bdata": "<base64>"}` — instead of a
    plain list, to shrink the payload sent to the JS frontend (which decodes
    it natively). Undo that here so the insight prompt actually sees numbers
    instead of silently getting `None`."""
    if isinstance(value, list):
        return value
    if isinstance(value, dict) and "bdata" in value and "dtype" in value:
        import base64

        import numpy as np

        raw = base64.b64decode(value["bdata"])
        return np.frombuffer(raw, dtype=np.dtype(value["dtype"])).tolist()
    return None


def generate_insight(provider: LLMProvider, request: str, figure_json: str) -> str:
    """Ask the LLM to narrate the real computed data behind a just-built
    chart, so the "insight" answers the user's question with actual numbers
    rather than guessing before execution."""
    figure = json.loads(figure_json)
    traces = []
    for trace in figure.get("data", [])[:5]:
        x = _decode_trace_values(trace.get("x"))
        y = _decode_trace_values(trace.get("y"))
        traces.append(
            {
                "type": trace.get("type"),
                "name": trace.get("name"),
                "x": x[:20] if x else None,
                "y": y[:20] if y else None,
            }
        )
    user = (
        f"User question: {request}\n\n"
        f"Chart data:\n{json.dumps(traces, indent=2, default=str)}\n\n"
        "Write the insight now."
    )
    text = provider.complete(INSIGHT_SYSTEM_PROMPT, user, max_tokens=600)
    return text.strip()

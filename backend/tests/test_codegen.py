import base64
import json

import numpy as np
import pandas as pd
import pytest

from app.agent.codegen import (
    GeneratedResponse,
    _decode_trace_values,
    _parse_response,
    generate_code,
    generate_insight,
)
from app.workbook.profiler import profile_workbook


def _profile():
    df = pd.DataFrame({"region": ["N", "S"], "amount": [10, 20]})
    return profile_workbook({"sales": df}, "sales")


class StubProvider:
    model = "stub"

    def __init__(self, response: str):
        self.response = response
        self.last_system = None
        self.last_user = None
        self.last_max_tokens = None

    def complete(self, system, user, max_tokens=16000):
        self.last_system = system
        self.last_user = user
        self.last_max_tokens = max_tokens
        return self.response


def test_parse_response_detects_no_chart_answer():
    result = _parse_response("NO_CHART_ANSWER: There are 4 rows in this sheet.")
    assert result == GeneratedResponse(kind="answer", text="There are 4 rows in this sheet.")


def test_parse_response_extracts_fenced_code():
    result = _parse_response("```python\nfig = px.bar(df, x='a', y='b')\n```")
    assert result.kind == "code"
    assert result.text == "fig = px.bar(df, x='a', y='b')"


def test_parse_response_falls_back_to_raw_text_when_no_fence():
    result = _parse_response("fig = px.bar(df, x='a', y='b')")
    assert result.kind == "code"
    assert result.text == "fig = px.bar(df, x='a', y='b')"


def test_generate_code_returns_answer_kind():
    provider = StubProvider("NO_CHART_ANSWER: This workbook has one sheet.")
    result = generate_code(provider, _profile(), "sales", "how many sheets?")
    assert result.kind == "answer"
    assert result.text == "This workbook has one sheet."


def test_generate_code_returns_code_kind():
    provider = StubProvider("```python\nfig = px.bar(df, x='region', y='amount')\n```")
    result = generate_code(provider, _profile(), "sales", "bar chart of amount by region")
    assert result.kind == "code"
    assert "px.bar" in result.text


def test_generate_insight_summarizes_figure_traces():
    figure_json = json.dumps(
        {
            "data": [{"type": "bar", "name": "amount", "x": ["N", "S"], "y": [10, 20]}],
            "layout": {},
        }
    )
    provider = StubProvider("North trails South by 10 units.")
    text = generate_insight(provider, "amount by region", figure_json)
    assert text == "North trails South by 10 units."
    # Insight calls should be cheaper/shorter than chart codegen calls.
    assert provider.last_max_tokens == 600
    assert "amount by region" in provider.last_user
    assert '"N"' in provider.last_user and '"S"' in provider.last_user


def test_generate_insight_truncates_long_traces():
    figure_json = json.dumps(
        {"data": [{"type": "bar", "name": "x", "x": list(range(50)), "y": list(range(50))}]}
    )
    provider = StubProvider("insight")
    generate_insight(provider, "req", figure_json)
    payload = json.loads(provider.last_user.split("Chart data:\n", 1)[1].split("\n\nWrite", 1)[0])
    assert len(payload[0]["x"]) == 20
    assert len(payload[0]["y"]) == 20


def test_decode_trace_values_handles_plain_list():
    assert _decode_trace_values([1, 2, 3]) == [1, 2, 3]


def test_decode_trace_values_handles_none():
    assert _decode_trace_values(None) is None


def test_decode_trace_values_decodes_plotly_binary_typed_array():
    """Regression test: fig.to_json() encodes numeric numpy arrays as a
    compact {"dtype", "bdata"} dict rather than a plain list (to shrink the
    payload sent to Plotly.js), which generate_insight must decode back into
    real numbers rather than silently treating the trace as empty."""
    values = np.array([430, 275, 440, 230], dtype="i2")
    encoded = {"dtype": "i2", "bdata": base64.b64encode(values.tobytes()).decode("ascii")}
    assert _decode_trace_values(encoded) == [430, 275, 440, 230]


def test_generate_insight_decodes_binary_encoded_y_values():
    values = np.array([430, 275, 440, 230], dtype="i2")
    figure_json = json.dumps(
        {
            "data": [
                {
                    "type": "bar",
                    "x": ["North", "South", "East", "West"],
                    "y": {
                        "dtype": "i2",
                        "bdata": base64.b64encode(values.tobytes()).decode("ascii"),
                    },
                }
            ]
        }
    )
    provider = StubProvider("insight")
    generate_insight(provider, "amount by region", figure_json)
    payload = json.loads(provider.last_user.split("Chart data:\n", 1)[1].split("\n\nWrite", 1)[0])
    assert payload[0]["y"] == [430, 275, 440, 230]

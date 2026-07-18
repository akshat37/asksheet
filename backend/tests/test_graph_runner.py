import json

import pandas as pd
import pytest

from app.agent.runner import run_generation
from app.llm.base import LLMError
from app.workbook.profiler import profile_workbook


def _profile_and_sheets():
    df = pd.DataFrame({"region": ["N", "S", "N", "S"], "amount": [10, 20, 30, 40]})
    sheets = {"sales": df}
    return profile_workbook(sheets, "sales"), sheets


def _event_types(profile, sheets, provider, request="amount by region"):
    lines = "".join(
        run_generation(provider, profile, "sales", request, sheets)
    ).splitlines()
    events = [json.loads(line) for line in lines]
    return events


GOOD_CODE = (
    "```python\n"
    "grouped = df.groupby('region', as_index=False)['amount'].sum()\n"
    "fig = px.bar(grouped, x='region', y='amount')\n"
    "```"
)
BAD_CODE = "```python\nfig = px.bar(df, x='does_not_exist', y='amount')\n```"
INSIGHT_TEXT = "North and South each contribute roughly half of total sales."


class StubProvider:
    model = "stub"

    def __init__(self, responses: list[str]):
        self._responses = list(responses)

    def complete(self, system, user, max_tokens=16000):
        return self._responses.pop(0)


def test_success_on_first_attempt():
    profile, sheets = _profile_and_sheets()
    events = _event_types(profile, sheets, StubProvider([GOOD_CODE, INSIGHT_TEXT]))
    types = [e["type"] for e in events]
    assert types == ["log", "code", "log", "result", "log", "insight", "done"]
    assert events[types.index("result")]["format"] == "plotly"
    assert events[types.index("insight")]["text"] == INSIGHT_TEXT


def test_repair_then_success():
    profile, sheets = _profile_and_sheets()
    events = _event_types(profile, sheets, StubProvider([BAD_CODE, GOOD_CODE, INSIGHT_TEXT]))
    types = [e["type"] for e in events]
    # generate(code) -> execute(fail->log) -> repair(code) -> execute(success->log+result)
    # -> insight(log+insight) -> done
    assert types == ["log", "code", "log", "code", "log", "result", "log", "insight", "done"]
    assert "repair" in events[4]["message"].lower() or "attempting" in events[4]["message"].lower()
    assert events[types.index("insight")]["text"] == INSIGHT_TEXT


def test_repair_then_fallback_image():
    profile, sheets = _profile_and_sheets()
    events = _event_types(profile, sheets, StubProvider([BAD_CODE, BAD_CODE]))
    types = [e["type"] for e in events]
    # Fallback path never reaches the insight node (no figure_json to narrate).
    assert types[-2] == "result"
    assert events[types.index("result")]["format"] == "image"
    assert types[-1] == "done"
    assert "insight" not in types


def test_generate_llm_error_short_circuits():
    profile, sheets = _profile_and_sheets()

    class FailingProvider:
        model = "stub"

        def complete(self, system, user, max_tokens=16000):
            raise LLMError("no key")

    events = _event_types(profile, sheets, FailingProvider())
    types = [e["type"] for e in events]
    assert types == ["log", "error", "done"]


def test_no_chart_answer_skips_execution_entirely():
    profile, sheets = _profile_and_sheets()
    events = _event_types(
        profile, sheets, StubProvider(["NO_CHART_ANSWER: This sheet has 4 rows."])
    )
    types = [e["type"] for e in events]
    assert types == ["log", "answer", "done"]
    assert events[types.index("answer")]["text"] == "This sheet has 4 rows."


def test_insight_failure_does_not_break_successful_chart():
    """If the insight call itself raises, the chart result still ships."""
    profile, sheets = _profile_and_sheets()

    class ProviderThatFailsOnSecondCall:
        model = "stub"

        def __init__(self):
            self.calls = 0

        def complete(self, system, user, max_tokens=16000):
            self.calls += 1
            if self.calls == 1:
                return GOOD_CODE
            raise LLMError("insight provider down")

    events = _event_types(profile, sheets, ProviderThatFailsOnSecondCall())
    types = [e["type"] for e in events]
    assert "result" in types
    assert events[types.index("result")]["format"] == "plotly"
    assert "insight" not in types  # no insight text emitted, but no error/crash either
    assert types[-1] == "done"

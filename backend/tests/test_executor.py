import json

import pandas as pd
import pytest

import app.agent.executor as executor_module
from app.agent.executor import ExecutionError, execute_code


def _sheets():
    df = pd.DataFrame({"region": ["N", "S", "N"], "amount": [10, 20, 30]})
    return df, {"data": df}


def test_execute_good_code_returns_plotly_json():
    df, sheets = _sheets()
    code = (
        "grouped = df.groupby('region', as_index=False)['amount'].sum()\n"
        "fig = px.bar(grouped, x='region', y='amount')\n"
    )
    result = execute_code(code, df, sheets)
    parsed = json.loads(result.figure_json)
    assert "data" in parsed and "layout" in parsed


def test_execute_missing_fig_raises():
    df, sheets = _sheets()
    with pytest.raises(ExecutionError):
        execute_code("x = 1\n", df, sheets)


def test_execute_runtime_error_raises():
    df, sheets = _sheets()
    with pytest.raises(ExecutionError):
        execute_code("fig = px.bar(df, x='nope', y='amount')\n", df, sheets)


def test_import_is_blocked():
    df, sheets = _sheets()
    with pytest.raises(ExecutionError):
        execute_code("import os\nfig = px.bar(df, x='region', y='amount')\n", df, sheets)


def test_execute_isolated_across_calls():
    """Each call gets a fresh subprocess, so no state (or a prior crash)
    leaks from one execution into the next."""
    df, sheets = _sheets()
    with pytest.raises(ExecutionError):
        execute_code("x = 1\n", df, sheets)  # no `fig` -> fails
    # A later, unrelated call must still succeed cleanly.
    result = execute_code("fig = px.bar(df, x='region', y='amount')\n", df, sheets)
    assert "fig=1" not in result.figure_json  # sanity: nothing from the prior run leaked in
    parsed = json.loads(result.figure_json)
    assert "data" in parsed


def test_execute_timeout_kills_hung_process(monkeypatch):
    monkeypatch.setattr(executor_module, "EXEC_TIMEOUT_SECONDS", 2)
    df, sheets = _sheets()
    with pytest.raises(ExecutionError) as exc_info:
        execute_code("while True:\n    pass\n", df, sheets)
    assert "exceeded" in str(exc_info.value).lower()
    assert exc_info.value.tb == "Timeout"

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.session import store
from app.workbook.profiler import profile_workbook

client = TestClient(app)


def _make_session() -> str:
    df = pd.DataFrame({"region": ["N", "S", "N", "S"], "amount": [10, 20, 30, 40]})
    sheets = {"sales": df}
    profile = profile_workbook(sheets, "sales")
    profile["relationships"] = []
    profile["recommended_charts"] = []
    return store.create(sheets, profile).id


def test_history_unknown_session_returns_404():
    res = client.get("/api/history/does-not-exist")
    assert res.status_code == 404


def test_history_starts_empty():
    sid = _make_session()
    res = client.get(f"/api/history/{sid}")
    assert res.status_code == 200
    assert res.json() == {"history": []}


def test_generate_appends_a_history_record_even_on_error(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    sid = _make_session()

    res = client.post(
        "/api/generate",
        json={"session_id": sid, "prompt": "bar chart of amount by region", "llm_mode": "server"},
    )
    assert res.status_code == 200

    history = client.get(f"/api/history/{sid}").json()["history"]
    assert len(history) == 1
    entry = history[0]
    assert entry["prompt"] == "bar chart of amount by region"
    assert entry["active_sheet"] == "sales"
    assert entry["error"] is not None  # no API key configured -> clean error, captured
    assert entry["code"] is None
    assert entry["result"] is None
    assert "created_at" in entry and "id" in entry


def test_history_accumulates_across_multiple_generate_calls(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    sid = _make_session()

    for prompt in ("first question", "second question"):
        res = client.post(
            "/api/generate", json={"session_id": sid, "prompt": prompt, "llm_mode": "server"}
        )
        assert res.status_code == 200

    history = client.get(f"/api/history/{sid}").json()["history"]
    assert [h["prompt"] for h in history] == ["first question", "second question"]

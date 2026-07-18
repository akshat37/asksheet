import json

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.session import store

client = TestClient(app)


def _make_session() -> str:
    df = pd.DataFrame({"region": ["N", "S", "N", "S"], "amount": [10, 20, 30, 40]})
    sheets = {"sales": df}
    from app.workbook.profiler import profile_workbook

    profile = profile_workbook(sheets, "sales")
    profile["relationships"] = []
    profile["recommended_charts"] = []
    session = store.create(sheets, profile)
    return session.id


def _event_types(response_text: str) -> list[str]:
    return [json.loads(line)["type"] for line in response_text.splitlines()]


def test_generate_server_mode_default(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    sid = _make_session()

    res = client.post(
        "/api/generate",
        json={"session_id": sid, "prompt": "chart", "llm_mode": "server"},
    )
    assert res.status_code == 200
    events = _event_types(res.text)
    assert events == ["error", "done"]  # no key configured -> clean LLMError, not a crash


def test_generate_browser_mode_stale_selection_falls_back(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    sid = _make_session()

    res = client.post(
        "/api/generate",
        json={
            "session_id": sid,
            "prompt": "chart",
            "llm_mode": "browser",
            "llm_settings": {"provider": "openai"},  # no browser key, no server key either
        },
    )
    assert res.status_code == 200
    events = _event_types(res.text)
    # Falls back to server config (anthropic), which also has no key -> still a clean error.
    assert events == ["error", "done"]


def test_generate_browser_mode_missing_base_url_for_openai_compatible(monkeypatch):
    sid = _make_session()
    res = client.post(
        "/api/generate",
        json={
            "session_id": sid,
            "prompt": "chart",
            "llm_mode": "browser",
            "llm_settings": {"provider": "openai_compatible", "api_key": "k"},
        },
    )
    assert res.status_code == 200
    events = json.loads(res.text.splitlines()[0])
    assert events["type"] == "error"
    assert "base url" in events["message"].lower()


def test_generate_unknown_session_returns_404():
    res = client.post(
        "/api/generate", json={"session_id": "does-not-exist", "prompt": "chart"}
    )
    assert res.status_code == 404

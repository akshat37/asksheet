import json

import pandas as pd
from fastapi.testclient import TestClient

from app.main import app
from app.session import store
from app.workbook.profiler import profile_workbook

client = TestClient(app)


def test_local_diagnostics_defaults_to_server_llm_model(monkeypatch, tmp_path):
    model_file = tmp_path / "model-Q4_K_M.gguf"
    model_file.write_bytes(b"0" * 1024)
    monkeypatch.setenv("LLM_MODEL", str(model_file))

    res = client.get("/api/local/diagnostics")
    assert res.status_code == 200
    body = res.json()
    assert body["model_path"] == str(model_file)
    assert body["model_exists"] is True
    assert body["gpu_backend"] in ("cuda", "metal", "cpu")
    assert body["quantization_hint"] is not None


def test_local_diagnostics_explicit_path_overrides_env(monkeypatch, tmp_path):
    monkeypatch.setenv("LLM_MODEL", "/some/other/path.gguf")
    res = client.get("/api/local/diagnostics", params={"model_path": ""})
    assert res.status_code == 200
    assert res.json()["model_path"] == ""
    assert res.json()["model_exists"] is False


def _make_session() -> str:
    df = pd.DataFrame({"region": ["N", "S"], "amount": [10, 20]})
    sheets = {"sales": df}
    profile = profile_workbook(sheets, "sales")
    profile["relationships"] = []
    profile["recommended_charts"] = []
    return store.create(sheets, profile).id


def test_generate_browser_mode_local_missing_file_is_clean_error():
    sid = _make_session()
    res = client.post(
        "/api/generate",
        json={
            "session_id": sid,
            "prompt": "chart",
            "llm_mode": "browser",
            "llm_settings": {"provider": "local", "model": "/does/not/exist.gguf"},
        },
    )
    assert res.status_code == 200
    events = [json.loads(line)["type"] for line in res.text.splitlines()]
    assert events == ["error", "done"]
    first = json.loads(res.text.splitlines()[0])
    assert "not found" in first["message"].lower()

import pytest

from app.config import LLMConfig
from app.llm.base import LLMError
from app.llm.dify_provider import DifyProvider
from app.llm.gemini_provider import GeminiProvider
from app.llm.openai_compatible_provider import OpenAICompatibleProvider
from app.llm.registry import get_provider


class _FakeResponse:
    def __init__(self, json_body, status=200, headers=None):
        self._json = json_body
        self.status_code = status
        self.headers = headers or {}

    def raise_for_status(self):
        if self.status_code >= 400:
            import requests

            raise requests.HTTPError(f"HTTP {self.status_code}")

    def json(self):
        return self._json


# ---------------------------------------------------------------------------
# OpenAI-compatible (openai / groq / deepseek / openai_compatible)
# ---------------------------------------------------------------------------


def test_openai_compatible_missing_key_raises():
    with pytest.raises(LLMError):
        OpenAICompatibleProvider(model="gpt-4.1-mini", api_key=None, base_url="https://x", provider_label="OpenAI")


def test_openai_compatible_missing_base_url_raises():
    with pytest.raises(LLMError):
        OpenAICompatibleProvider(model="gpt-4.1-mini", api_key="k", base_url=None, provider_label="OpenAI")


def test_openai_compatible_complete_parses_response(monkeypatch):
    captured = {}

    def fake_post(url, headers=None, json=None, timeout=None):
        captured["url"] = url
        captured["json"] = json
        return _FakeResponse({"choices": [{"message": {"content": "```python\nfig=1\n```"}}]})

    monkeypatch.setattr("app.llm.openai_compatible_provider.requests.post", fake_post)
    provider = OpenAICompatibleProvider(
        model="gpt-4.1-mini", api_key="k", base_url="https://api.openai.com/v1", provider_label="OpenAI"
    )
    text = provider.complete("system", "user")
    assert "fig=1" in text
    assert captured["url"] == "https://api.openai.com/v1/chat/completions"
    assert captured["json"]["messages"][0]["role"] == "system"


def test_openai_compatible_bad_response_shape_raises(monkeypatch):
    monkeypatch.setattr(
        "app.llm.openai_compatible_provider.requests.post",
        lambda *a, **k: _FakeResponse({"unexpected": True}),
    )
    provider = OpenAICompatibleProvider(model="m", api_key="k", base_url="https://x", provider_label="OpenAI")
    with pytest.raises(LLMError):
        provider.complete("s", "u")


# ---------------------------------------------------------------------------
# Gemini
# ---------------------------------------------------------------------------


def test_gemini_missing_key_raises():
    with pytest.raises(LLMError):
        GeminiProvider(model="gemini-3-flash-preview", api_key=None, base_url=None)


def test_gemini_complete_parses_response(monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        assert headers == {"x-goog-api-key": "k"}
        return _FakeResponse({"candidates": [{"content": {"parts": [{"text": "fig=2"}]}}]})

    monkeypatch.setattr("app.llm.gemini_provider.requests.post", fake_post)
    provider = GeminiProvider(model="gemini-3-flash-preview", api_key="k", base_url=None)
    assert provider.complete("s", "u") == "fig=2"


def test_gemini_key_never_appears_in_request_url(monkeypatch):
    """Regression test: the key must travel in a header, never a query
    param, so it can't leak through error messages or logged URLs."""
    def fake_post(url, headers=None, json=None, timeout=None):
        assert "supersecretkey" not in url
        return _FakeResponse({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

    monkeypatch.setattr("app.llm.gemini_provider.requests.post", fake_post)
    provider = GeminiProvider(model="gemini-3-flash-preview", api_key="supersecretkey", base_url=None)
    provider.complete("s", "u")


def test_gemini_retries_on_429_then_succeeds(monkeypatch):
    """A transient rate-limit should be retried with backoff, not surfaced
    as an immediate failure — 429s from heavy usage are often short-lived."""
    calls = {"n": 0}
    sleeps = []

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["n"] += 1
        if calls["n"] < 3:
            return _FakeResponse({}, status=429, headers={"Retry-After": "1"})
        return _FakeResponse({"candidates": [{"content": {"parts": [{"text": "ok"}]}}]})

    monkeypatch.setattr("app.llm.gemini_provider.requests.post", fake_post)
    monkeypatch.setattr("app.llm.gemini_provider.time.sleep", lambda s: sleeps.append(s))
    provider = GeminiProvider(model="gemini-3-flash-preview", api_key="k", base_url=None)
    assert provider.complete("s", "u") == "ok"
    assert calls["n"] == 3
    assert sleeps == [1.0, 1.0]


def test_gemini_gives_up_after_max_retries_on_persistent_429(monkeypatch):
    calls = {"n": 0}

    def fake_post(url, headers=None, json=None, timeout=None):
        calls["n"] += 1
        return _FakeResponse({}, status=429)

    monkeypatch.setattr("app.llm.gemini_provider.requests.post", fake_post)
    monkeypatch.setattr("app.llm.gemini_provider.time.sleep", lambda s: None)
    provider = GeminiProvider(model="gemini-3-flash-preview", api_key="k", base_url=None)
    with pytest.raises(LLMError):
        provider.complete("s", "u")
    assert calls["n"] == 4  # initial attempt + 3 retries


# ---------------------------------------------------------------------------
# Dify
# ---------------------------------------------------------------------------


def test_dify_missing_base_url_raises():
    with pytest.raises(LLMError):
        DifyProvider(api_key="k", base_url=None)


def test_dify_complete_parses_response(monkeypatch):
    def fake_post(url, headers=None, json=None, timeout=None):
        assert url.endswith("/chat-messages")
        assert "system" in json["query"]
        return _FakeResponse({"answer": "fig=3"})

    monkeypatch.setattr("app.llm.dify_provider.requests.post", fake_post)
    provider = DifyProvider(api_key="k", base_url="https://api.dify.ai/v1")
    assert provider.complete("system", "user") == "fig=3"


# ---------------------------------------------------------------------------
# Registry wiring
# ---------------------------------------------------------------------------


def test_registry_resolves_each_known_provider():
    cases = [
        ("anthropic", "claude-opus-4-8"),
        ("openai", "gpt-4.1-mini"),
        ("groq", "llama-3.3-70b-versatile"),
        ("deepseek", "deepseek-v4-flash"),
        ("gemini", "gemini-3-flash-preview"),
    ]
    for provider_name, model in cases:
        cfg = LLMConfig(provider=provider_name, model=model, api_key="k", base_url=None)
        provider = get_provider(cfg)
        assert provider.model == model


def test_registry_dify_and_openai_compatible():
    cfg = LLMConfig(provider="dify", model="", api_key="k", base_url="https://api.dify.ai/v1")
    assert get_provider(cfg).model == "dify"

    cfg = LLMConfig(provider="openai_compatible", model="my-model", api_key="k", base_url="https://x")
    assert get_provider(cfg).model == "my-model"


def test_registry_openai_compatible_without_base_url_raises():
    cfg = LLMConfig(provider="openai_compatible", model="my-model", api_key="k", base_url=None)
    with pytest.raises(LLMError):
        get_provider(cfg)


def test_registry_local_requires_valid_model_path():
    cfg = LLMConfig(provider="local", model="", api_key=None, base_url=None)
    with pytest.raises(LLMError):
        get_provider(cfg)


def test_registry_local_resolves_with_valid_model(tmp_path, monkeypatch):
    import sys
    import types

    fake_module = types.ModuleType("llama_cpp")

    class _FakeLlama:
        def __init__(self, **kwargs):
            pass

    fake_module.Llama = _FakeLlama
    monkeypatch.setitem(sys.modules, "llama_cpp", fake_module)

    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"0")
    cfg = LLMConfig(provider="local", model=str(model_file), api_key=None, base_url=None)
    provider = get_provider(cfg)
    assert provider.model == str(model_file)


def test_registry_unknown_provider():
    cfg = LLMConfig(provider="not-a-real-provider", model="", api_key=None, base_url=None)
    with pytest.raises(LLMError):
        get_provider(cfg)

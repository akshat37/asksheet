import sys
import types

import pytest

import app.llm.local_provider as local_provider_module
from app.llm.base import LLMError
from app.llm.local_provider import LocalLlamaProvider


class _FakeLlama:
    """Stand-in for llama_cpp.Llama — mirrors the real class's constructor
    signature and the OpenAI-shaped create_chat_completion() response."""

    def __init__(self, model_path, n_ctx, n_gpu_layers, verbose):
        self.model_path = model_path
        self.n_ctx = n_ctx
        self.n_gpu_layers = n_gpu_layers

    def create_chat_completion(self, messages, max_tokens):
        return {"choices": [{"message": {"content": f"fig=1  # ctx={self.n_ctx}"}}]}


@pytest.fixture
def fake_llama_cpp(monkeypatch):
    fake_module = types.ModuleType("llama_cpp")
    fake_module.Llama = _FakeLlama
    monkeypatch.setitem(sys.modules, "llama_cpp", fake_module)
    local_provider_module._model_cache.clear()
    yield fake_module
    local_provider_module._model_cache.clear()


def test_missing_model_path_raises():
    with pytest.raises(LLMError, match="LLM_MODEL"):
        LocalLlamaProvider(model_path="")


def test_missing_file_raises(tmp_path):
    with pytest.raises(LLMError, match="not found"):
        LocalLlamaProvider(model_path=str(tmp_path / "does-not-exist.gguf"))


def test_missing_llama_cpp_package_raises(tmp_path, monkeypatch):
    monkeypatch.setitem(sys.modules, "llama_cpp", None)  # force ImportError regardless of env
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"0")
    with pytest.raises(LLMError, match="llama-cpp-python"):
        LocalLlamaProvider(model_path=str(model_file))


def test_complete_uses_configured_ctx(tmp_path, fake_llama_cpp):
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"0")
    provider = LocalLlamaProvider(model_path=str(model_file), n_ctx=4096, n_gpu_layers=0)
    text = provider.complete("system", "user")
    assert "fig=1" in text
    assert "ctx=4096" in text


def test_model_is_cached_across_calls(tmp_path, fake_llama_cpp):
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"0")
    provider = LocalLlamaProvider(model_path=str(model_file))
    llama1 = provider._get_llama()
    llama2 = provider._get_llama()
    assert llama1 is llama2


def test_different_config_gets_separate_cache_entry(tmp_path, fake_llama_cpp):
    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"0")
    provider_a = LocalLlamaProvider(model_path=str(model_file), n_ctx=2048)
    provider_b = LocalLlamaProvider(model_path=str(model_file), n_ctx=8192)
    assert provider_a._get_llama() is not provider_b._get_llama()


def test_bad_response_shape_raises(tmp_path, monkeypatch):
    class _BrokenLlama:
        def __init__(self, **kwargs):
            pass

        def create_chat_completion(self, **kwargs):
            return {"unexpected": True}

    fake_module = types.ModuleType("llama_cpp")
    fake_module.Llama = _BrokenLlama
    monkeypatch.setitem(sys.modules, "llama_cpp", fake_module)
    local_provider_module._model_cache.clear()

    model_file = tmp_path / "model.gguf"
    model_file.write_bytes(b"0")
    provider = LocalLlamaProvider(model_path=str(model_file))
    with pytest.raises(LLMError, match="Unexpected local model response"):
        provider.complete("s", "u")
    local_provider_module._model_cache.clear()

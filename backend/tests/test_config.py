from app.config import get_local_llm_options, resolve_effective_config


def test_server_mode_ignores_browser_settings(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    cfg = resolve_effective_config(
        mode="server", browser_provider="openai", browser_api_key="browser-key"
    )
    assert cfg.provider == "anthropic"
    assert cfg.api_key == "server-key"


def test_browser_mode_with_browser_key_wins(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    cfg = resolve_effective_config(
        mode="browser", browser_provider="openai", browser_api_key="browser-key"
    )
    assert cfg.provider == "openai"
    assert cfg.api_key == "browser-key"


def test_browser_mode_falls_back_to_server_key_for_same_provider(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    monkeypatch.setenv("GROQ_API_KEY", "server-groq-key")
    # Browser picked groq but didn't supply its own key -> server's groq key is used.
    cfg = resolve_effective_config(mode="browser", browser_provider="groq", browser_api_key=None)
    assert cfg.provider == "groq"
    assert cfg.api_key == "server-groq-key"


def test_browser_mode_stale_selection_falls_back_to_server_config(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    # Browser previously chose openai but has no browser key, and the server
    # has no openai key either -> fall back entirely to server config.
    cfg = resolve_effective_config(mode="browser", browser_provider="openai", browser_api_key=None)
    assert cfg.provider == "anthropic"
    assert cfg.api_key == "server-key"


def test_browser_mode_no_provider_selected_uses_server_config(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    cfg = resolve_effective_config(mode="browser", browser_provider=None)
    assert cfg.provider == "anthropic"


def test_browser_mode_local_provider_needs_no_key(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "anthropic")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "server-key")
    # `local` has no API key at all -> must NOT trigger the stale-settings
    # fallback just because browser_api_key is None.
    cfg = resolve_effective_config(
        mode="browser",
        browser_provider="local",
        browser_model="/path/to/model.gguf",
        browser_api_key=None,
    )
    assert cfg.provider == "local"
    assert cfg.model == "/path/to/model.gguf"


def test_get_local_llm_options_defaults(monkeypatch):
    monkeypatch.delenv("LOCAL_LLM_CTX", raising=False)
    monkeypatch.delenv("LOCAL_LLM_GPU_LAYERS", raising=False)
    n_ctx, n_gpu_layers = get_local_llm_options()
    assert n_ctx == 8192
    assert n_gpu_layers == -1


def test_get_local_llm_options_from_env(monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_CTX", "4096")
    monkeypatch.setenv("LOCAL_LLM_GPU_LAYERS", "0")
    n_ctx, n_gpu_layers = get_local_llm_options()
    assert n_ctx == 4096
    assert n_gpu_layers == 0


def test_get_local_llm_options_ignores_invalid_values(monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_CTX", "not-a-number")
    n_ctx, _ = get_local_llm_options()
    assert n_ctx == 8192

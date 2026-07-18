"""Environment-driven configuration and provider resolution.

The AI layer is provider-neutral: `LLM_PROVIDER` selects an implementation and
each provider reads its own API key. `resolve_effective_config()` also
implements the browser-vs-server precedence rule from the spec: a browser can
override the provider/model/key per request via the Settings tab, but if the
browser selects a provider with no browser-supplied key AND that provider has
no key configured on the server either, the server's own configuration wins —
this prevents stale browser settings from silently breaking requests.
"""
from __future__ import annotations

import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()  # load backend/.env if present

# Per-provider default model. Overridable with LLM_MODEL.
DEFAULT_MODELS = {
    "anthropic": "claude-opus-4-8",
    "claude": "claude-opus-4-8",
    "openai": "gpt-4.1-mini",
    "gpt": "gpt-4.1-mini",
    "gemini": "gemini-3-flash-preview",
    "groq": "llama-3.3-70b-versatile",
    "deepseek": "deepseek-v4-flash",
}

# Which env var holds each provider's API key.
API_KEY_ENV = {
    "anthropic": "ANTHROPIC_API_KEY",
    "claude": "ANTHROPIC_API_KEY",
    "openai": "OPENAI_API_KEY",
    "gpt": "OPENAI_API_KEY",
    "gemini": "GEMINI_API_KEY",
    "groq": "GROQ_API_KEY",
    "deepseek": "DEEPSEEK_API_KEY",
    "dify": "DIFY_API_KEY",
    "diffyai": "DIFY_API_KEY",
    "openai_compatible": "LLM_API_KEY",
}

# Built-in default API endpoint per provider (OpenAI-compatible providers use
# an OpenAI-shaped /chat/completions route at their own host). Providers with
# no entry here (dify/diffyai, openai_compatible) require LLM_BASE_URL.
DEFAULT_BASE_URLS = {
    "openai": "https://api.openai.com/v1",
    "gpt": "https://api.openai.com/v1",
    "groq": "https://api.groq.com/openai/v1",
    "deepseek": "https://api.deepseek.com/v1",
    "gemini": "https://generativelanguage.googleapis.com/v1beta",
}

# Providers that don't need an API key at all (per the spec's table, `local`'s
# key is "Optional") — the stale-browser-settings fallback in
# resolve_effective_config() must not trigger just because no key was given.
_NO_KEY_REQUIRED = {"local"}


@dataclass
class LLMConfig:
    provider: str
    model: str
    api_key: str | None
    base_url: str | None


def resolve_base_url(provider: str, override: str | None) -> str | None:
    return override or DEFAULT_BASE_URLS.get(provider)


def get_llm_config() -> LLMConfig:
    provider = os.getenv("LLM_PROVIDER", "anthropic").strip().lower()
    model = os.getenv("LLM_MODEL") or DEFAULT_MODELS.get(provider, "")
    key_env = API_KEY_ENV.get(provider)
    api_key = os.getenv(key_env) if key_env else None
    base_url = os.getenv("LLM_BASE_URL")
    return LLMConfig(provider=provider, model=model, api_key=api_key, base_url=base_url)


def resolve_effective_config(
    mode: str,
    browser_provider: str | None = None,
    browser_model: str | None = None,
    browser_base_url: str | None = None,
    browser_api_key: str | None = None,
) -> LLMConfig:
    """Apply the browser-vs-server precedence rule described in the module
    docstring. `mode` is "server" (env only) or "browser" (per-browser
    Settings tab values, with the stale-settings fallback)."""
    server_cfg = get_llm_config()

    if mode != "browser" or not browser_provider:
        return server_cfg

    provider = browser_provider.strip().lower()
    key_env = API_KEY_ENV.get(provider)
    server_key_for_provider = os.getenv(key_env) if key_env else None

    effective_key = browser_api_key or server_key_for_provider
    if not effective_key and provider not in _NO_KEY_REQUIRED:
        # Browser chose a provider it has no key for, and the server isn't
        # configured for that provider either -> ignore the (likely stale)
        # browser selection and use whatever the server is actually set up for.
        return server_cfg

    model = browser_model or DEFAULT_MODELS.get(provider, "")
    base_url = browser_base_url or os.getenv("LLM_BASE_URL")
    return LLMConfig(provider=provider, model=model, api_key=effective_key, base_url=base_url)


def get_local_llm_options() -> tuple[int, int]:
    """(n_ctx, n_gpu_layers) for the local llama.cpp provider, from
    LOCAL_LLM_CTX / LOCAL_LLM_GPU_LAYERS env vars, falling back to
    llama-cpp-python's own defaults if unset or invalid."""

    def _int_env(name: str, default: int) -> int:
        raw = os.getenv(name)
        if not raw:
            return default
        try:
            return int(raw)
        except ValueError:
            return default

    return _int_env("LOCAL_LLM_CTX", 8192), _int_env("LOCAL_LLM_GPU_LAYERS", -1)

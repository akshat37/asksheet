"""Resolve LLM_PROVIDER (or a browser-supplied override) to a concrete
provider instance.

Implemented: anthropic/claude, openai/gpt, groq, deepseek, openai_compatible
(all OpenAI-shaped chat/completions), gemini, dify/diffyai, and local
(llama-cpp-python running a local GGUF model).
"""
from __future__ import annotations

from ..config import LLMConfig, get_llm_config, get_local_llm_options, resolve_base_url
from .anthropic_provider import AnthropicProvider
from .base import LLMError, LLMProvider
from .dify_provider import DifyProvider
from .gemini_provider import GeminiProvider
from .local_provider import LocalLlamaProvider
from .openai_compatible_provider import OpenAICompatibleProvider

_OPENAI_SHAPED_LABELS = {"openai": "OpenAI", "gpt": "OpenAI", "groq": "Groq", "deepseek": "DeepSeek"}


def get_provider(config: LLMConfig | None = None) -> LLMProvider:
    cfg = config or get_llm_config()
    provider = cfg.provider

    if provider in ("anthropic", "claude"):
        return AnthropicProvider(model=cfg.model, api_key=cfg.api_key)

    if provider in _OPENAI_SHAPED_LABELS:
        base_url = resolve_base_url(provider, cfg.base_url)
        return OpenAICompatibleProvider(
            model=cfg.model,
            api_key=cfg.api_key,
            base_url=base_url,
            provider_label=_OPENAI_SHAPED_LABELS[provider],
        )

    if provider == "openai_compatible":
        return OpenAICompatibleProvider(
            model=cfg.model,
            api_key=cfg.api_key,
            base_url=cfg.base_url,  # no built-in default: spec marks this "Required"
            provider_label="OpenAI-compatible",
        )

    if provider == "gemini":
        return GeminiProvider(
            model=cfg.model, api_key=cfg.api_key, base_url=resolve_base_url(provider, cfg.base_url)
        )

    if provider in ("dify", "diffyai"):
        return DifyProvider(api_key=cfg.api_key, base_url=cfg.base_url)

    if provider == "local":
        n_ctx, n_gpu_layers = get_local_llm_options()
        return LocalLlamaProvider(model_path=cfg.model, n_ctx=n_ctx, n_gpu_layers=n_gpu_layers)

    raise LLMError(f"Unknown LLM_PROVIDER: '{provider}'.")

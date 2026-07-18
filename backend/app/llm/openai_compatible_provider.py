"""Generic OpenAI-compatible chat-completions provider.

Used directly for `openai_compatible`, and as the implementation for any
provider whose API mirrors OpenAI's /chat/completions shape (openai, groq,
deepseek). Talks over plain HTTP via `requests` rather than the `openai` SDK
to keep the provider layer's dependency footprint small.
"""
from __future__ import annotations

import requests

from .base import LLMError

_TIMEOUT_SECONDS = 120


class OpenAICompatibleProvider:
    def __init__(
        self,
        model: str,
        api_key: str | None,
        base_url: str | None,
        provider_label: str,
    ):
        if not api_key:
            raise LLMError(
                f"No API key configured for provider '{provider_label}'. "
                f"Set the matching key in backend/.env or via the Settings tab."
            )
        if not base_url:
            raise LLMError(
                f"No base URL configured for provider '{provider_label}'. Set LLM_BASE_URL."
            )
        if not model:
            raise LLMError(
                f"No model configured for provider '{provider_label}'. Set LLM_MODEL."
            )
        self.model = model
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._provider_label = provider_label

    def complete(self, system: str, user: str, max_tokens: int = 16000) -> str:
        try:
            resp = requests.post(
                f"{self._base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self.model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                    "max_tokens": max_tokens,
                },
                timeout=_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise LLMError(f"{self._provider_label} request failed: {exc}") from exc

        data = resp.json()
        try:
            return data["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected {self._provider_label} response shape: {data}") from exc

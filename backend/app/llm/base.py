"""Provider-neutral LLM interface.

Every provider implements `complete()`, returning the full assistant text for a
system prompt + user message. Streaming to the client is handled at the agent
layer; providers stream internally to avoid request timeouts on long outputs.
"""
from __future__ import annotations

from typing import Protocol


class LLMError(RuntimeError):
    """Raised when a provider is misconfigured or the API call fails."""


class LLMProvider(Protocol):
    model: str

    def complete(self, system: str, user: str, max_tokens: int = 16000) -> str:
        """Return the assistant's full text response."""
        ...

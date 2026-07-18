"""Anthropic (Claude) provider.

Uses the official `anthropic` SDK with streaming and adaptive thinking. Default
model is claude-opus-4-8 (overridable via LLM_MODEL). Streaming avoids HTTP
timeouts on long generations; we accumulate and return the final text.
"""
from __future__ import annotations

from .base import LLMError


class AnthropicProvider:
    def __init__(self, model: str, api_key: str | None):
        if not api_key:
            raise LLMError(
                "ANTHROPIC_API_KEY is not set. Copy backend/.env.example to "
                "backend/.env and add your key."
            )
        try:
            import anthropic  # imported lazily so upload/profiling work without the SDK
        except ImportError as exc:  # pragma: no cover
            raise LLMError("The 'anthropic' package is not installed.") from exc

        self.model = model or "claude-opus-4-8"
        self._client = anthropic.Anthropic(api_key=api_key)

    def complete(self, system: str, user: str, max_tokens: int = 16000) -> str:
        try:
            with self._client.messages.stream(
                model=self.model,
                max_tokens=max_tokens,
                system=system,
                thinking={"type": "adaptive"},
                output_config={"effort": "high"},
                messages=[{"role": "user", "content": user}],
            ) as stream:
                message = stream.get_final_message()
        except Exception as exc:  # noqa: BLE001 - normalize SDK errors
            raise LLMError(f"Anthropic request failed: {exc}") from exc

        return "".join(
            block.text for block in message.content if getattr(block, "type", "") == "text"
        )

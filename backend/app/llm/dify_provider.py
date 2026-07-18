"""Dify provider — calls a Dify chat application's Service API.

Dify chat apps configure their system behavior in the Dify console rather than
accepting a raw system prompt per API call, so the system prompt is prepended
to the query as the closest available equivalent.
"""
from __future__ import annotations

import requests

from .base import LLMError

_TIMEOUT_SECONDS = 120


class DifyProvider:
    def __init__(self, api_key: str | None, base_url: str | None):
        if not api_key:
            raise LLMError(
                "DIFY_API_KEY is not set. Copy backend/.env.example to "
                "backend/.env and add your key."
            )
        if not base_url:
            raise LLMError(
                "Dify requires LLM_BASE_URL pointing at its /v1 API root "
                "(e.g. https://api.dify.ai/v1, or your self-hosted instance)."
            )
        self.model = "dify"
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")

    def complete(self, system: str, user: str, max_tokens: int = 16000) -> str:
        try:
            resp = requests.post(
                f"{self._base_url}/chat-messages",
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "inputs": {},
                    "query": f"{system}\n\n{user}",
                    "response_mode": "blocking",
                    "user": "asksheet",
                },
                timeout=_TIMEOUT_SECONDS,
            )
            resp.raise_for_status()
        except requests.RequestException as exc:
            raise LLMError(f"Dify request failed: {exc}") from exc

        data = resp.json()
        answer = data.get("answer")
        if not answer:
            raise LLMError(f"Unexpected Dify response shape: {data}")
        return answer

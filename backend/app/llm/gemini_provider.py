"""Gemini provider via Google's Generative Language REST API (no SDK
dependency, to keep the provider layer lightweight)."""
from __future__ import annotations

import time

import requests

from .base import LLMError

_TIMEOUT_SECONDS = 120
_DEFAULT_BASE_URL = "https://generativelanguage.googleapis.com/v1beta"
_MAX_RETRIES = 3
_BACKOFF_SECONDS = [5, 15, 30]  # used when the response has no Retry-After header


def _retry_delay(resp: requests.Response, attempt: int) -> float:
    retry_after = resp.headers.get("Retry-After")
    if retry_after is not None:
        try:
            return float(retry_after)
        except ValueError:
            pass
    return _BACKOFF_SECONDS[min(attempt, len(_BACKOFF_SECONDS) - 1)]


class GeminiProvider:
    def __init__(self, model: str, api_key: str | None, base_url: str | None):
        if not api_key:
            raise LLMError(
                "GEMINI_API_KEY is not set. Copy backend/.env.example to "
                "backend/.env and add your key."
            )
        self.model = model or "gemini-3-flash-preview"
        self._api_key = api_key
        self._base_url = (base_url or _DEFAULT_BASE_URL).rstrip("/")

    def complete(self, system: str, user: str, max_tokens: int = 16000) -> str:
        # The key goes in a header, not the `?key=` query param — requests'
        # error messages (and the `resp.url` they embed) would otherwise leak
        # the raw key into user-facing error text and stored session history.
        url = f"{self._base_url}/models/{self.model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }

        resp = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                resp = requests.post(
                    url,
                    headers={"x-goog-api-key": self._api_key},
                    json=payload,
                    timeout=_TIMEOUT_SECONDS,
                )
            except requests.RequestException as exc:
                raise LLMError(f"Gemini request failed: {exc}") from exc

            if resp.status_code != 429 or attempt == _MAX_RETRIES:
                break
            time.sleep(_retry_delay(resp, attempt))

        try:
            resp.raise_for_status()
        except requests.HTTPError as exc:
            raise LLMError(f"Gemini request failed: {exc}") from exc

        data = resp.json()
        try:
            parts = data["candidates"][0]["content"]["parts"]
            return "".join(p.get("text", "") for p in parts)
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected Gemini response shape: {data}") from exc

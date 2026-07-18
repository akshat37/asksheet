"""Local LLM provider via llama-cpp-python (llama.cpp bindings).

Loads a local GGUF model file (LLM_MODEL as a filesystem path). Loaded models
are cached per (path, n_ctx, n_gpu_layers) for the life of the process, since
loading a multi-GB GGUF file is expensive — repeated requests against the same
configuration reuse the already-loaded model instead of reloading it.
"""
from __future__ import annotations

import os
import threading
from typing import Any

from .base import LLMError

_DEFAULT_N_CTX = 8192
_DEFAULT_N_GPU_LAYERS = -1  # llama-cpp-python convention: -1 = offload all layers if supported

_model_cache: dict[tuple[str, int, int], Any] = {}
_cache_lock = threading.Lock()


class LocalLlamaProvider:
    def __init__(
        self,
        model_path: str,
        n_ctx: int | None = None,
        n_gpu_layers: int | None = None,
    ):
        if not model_path:
            raise LLMError(
                "LLM_MODEL must be set to a path to a local .gguf model file "
                "when LLM_PROVIDER=local."
            )
        if not os.path.isfile(model_path):
            raise LLMError(f"Local model file not found: {model_path}")

        try:
            import llama_cpp  # noqa: F401
        except ImportError as exc:
            raise LLMError(
                "The 'llama-cpp-python' package is not installed. Install it "
                "with `pip install llama-cpp-python` (use a CUDA/Metal build "
                "variant for GPU offload) to use LLM_PROVIDER=local."
            ) from exc

        self.model = model_path
        self._n_ctx = n_ctx if n_ctx is not None else _DEFAULT_N_CTX
        self._n_gpu_layers = n_gpu_layers if n_gpu_layers is not None else _DEFAULT_N_GPU_LAYERS

    def _get_llama(self) -> Any:
        import llama_cpp

        key = (self.model, self._n_ctx, self._n_gpu_layers)
        with _cache_lock:
            if key not in _model_cache:
                try:
                    _model_cache[key] = llama_cpp.Llama(
                        model_path=self.model,
                        n_ctx=self._n_ctx,
                        n_gpu_layers=self._n_gpu_layers,
                        verbose=False,
                    )
                except Exception as exc:  # noqa: BLE001
                    raise LLMError(f"Failed to load local model '{self.model}': {exc}") from exc
            return _model_cache[key]

    def complete(self, system: str, user: str, max_tokens: int = 16000) -> str:
        llama = self._get_llama()
        try:
            response = llama.create_chat_completion(
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": user},
                ],
                max_tokens=max_tokens,
            )
        except Exception as exc:  # noqa: BLE001
            raise LLMError(f"Local model inference failed: {exc}") from exc

        try:
            return response["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise LLMError(f"Unexpected local model response shape: {response}") from exc

"""GET /api/local/diagnostics — local LLM readiness: GPU backend guess,
whether llama-cpp-python is installed, and model-size sizing warnings for a
candidate .gguf model path (defaults to the server's configured LLM_MODEL)."""
from __future__ import annotations

import os

from fastapi import APIRouter

from ..llm.local_diagnostics import diagnose

router = APIRouter()


@router.get("/local/diagnostics")
def local_diagnostics(model_path: str | None = None):
    path = model_path if model_path is not None else os.getenv("LLM_MODEL", "")
    return diagnose(path)

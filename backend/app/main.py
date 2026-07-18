"""AskSheet FastAPI application entry point."""
from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api import generate, history, local, upload
from .config import get_llm_config

app = FastAPI(title="AskSheet", version="0.1.0")

# Dev CORS: allow the Vite dev server. Tighten for production.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "http://127.0.0.1:5173"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(upload.router, prefix="/api")
app.include_router(generate.router, prefix="/api")
app.include_router(local.router, prefix="/api")
app.include_router(history.router, prefix="/api")


@app.get("/api/health")
def health():
    cfg = get_llm_config()
    if cfg.provider == "local":
        configured = bool(cfg.model) and os.path.isfile(cfg.model)
    else:
        configured = bool(cfg.api_key)
    return {
        "status": "ok",
        "provider": cfg.provider,
        "model": cfg.model,
        "llm_configured": configured,
    }

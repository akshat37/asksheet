"""POST /api/generate — stream an NDJSON run for a prompt against a session."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from .. import events
from ..agent.runner import run_generation
from ..config import resolve_effective_config
from ..llm.base import LLMError
from ..llm.registry import get_provider
from ..session import store

router = APIRouter()


class BrowserLLMSettings(BaseModel):
    """Per-browser provider override sent from the Settings tab. Never
    persisted server-side — used only for this request."""

    provider: str
    model: str | None = None
    base_url: str | None = None
    api_key: str | None = None


class GenerateRequest(BaseModel):
    session_id: str
    prompt: str
    active_sheet: str | None = None
    llm_mode: Literal["server", "browser"] = "server"
    llm_settings: BrowserLLMSettings | None = None


@router.post("/generate")
def generate(req: GenerateRequest):
    session = store.get(req.session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Unknown session_id.")

    active_sheet = req.active_sheet or session.active_sheet
    if active_sheet not in session.sheets:
        raise HTTPException(status_code=400, detail=f"Unknown sheet: {active_sheet}.")
    session.active_sheet = active_sheet
    session.profile["active_sheet"] = active_sheet

    settings = req.llm_settings
    llm_config = resolve_effective_config(
        mode=req.llm_mode,
        browser_provider=settings.provider if settings else None,
        browser_model=settings.model if settings else None,
        browser_base_url=settings.base_url if settings else None,
        browser_api_key=settings.api_key if settings else None,
    )

    def stream():
        record: dict[str, Any] = {
            "id": uuid.uuid4().hex,
            "prompt": req.prompt,
            "active_sheet": active_sheet,
            "created_at": datetime.now(timezone.utc).isoformat(),
            "code": None,
            "result": None,
            "answer": None,
            "insight": None,
            "error": None,
        }
        try:
            provider = get_provider(llm_config)
        except LLMError as exc:
            yield events.error(str(exc))
            yield events.done()
            record["error"] = str(exc)
            session.history.append(record)
            return

        for line in run_generation(
            provider, session.profile, active_sheet, req.prompt, session.sheets
        ):
            yield line
            ev = json.loads(line)
            if ev["type"] == "code":
                record["code"] = ev["code"]
            elif ev["type"] == "result":
                record["result"] = {"format": ev["format"], "data": ev["data"]}
            elif ev["type"] == "answer":
                record["answer"] = ev["text"]
            elif ev["type"] == "insight":
                record["insight"] = ev["text"]
            elif ev["type"] == "error":
                record["error"] = ev["message"]

        session.history.append(record)

    return StreamingResponse(stream(), media_type="application/x-ndjson")

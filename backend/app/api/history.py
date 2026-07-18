"""GET /api/history/{session_id} — past questions/answers for a session."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..session import store

router = APIRouter()


@router.get("/history/{session_id}")
def get_history(session_id: str):
    session = store.get(session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Unknown session_id.")
    return {"history": session.history}

"""In-memory session store for uploaded workbooks.

Single-process only (MVP). Each upload gets a session_id; the workbook (all
sheets) and its profile are kept in memory so generate requests don't re-upload.
"""
from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from typing import Any

import pandas as pd


@dataclass
class Session:
    id: str
    sheets: dict[str, pd.DataFrame]
    profile: dict[str, Any]
    active_sheet: str
    history: list[dict[str, Any]] = field(default_factory=list)


class SessionStore:
    def __init__(self) -> None:
        self._sessions: dict[str, Session] = {}

    def create(self, sheets: dict[str, pd.DataFrame], profile: dict[str, Any]) -> Session:
        sid = uuid.uuid4().hex
        active = profile["active_sheet"]
        session = Session(id=sid, sheets=sheets, profile=profile, active_sheet=active)
        self._sessions[sid] = session
        return session

    def get(self, session_id: str) -> Session | None:
        return self._sessions.get(session_id)


store = SessionStore()

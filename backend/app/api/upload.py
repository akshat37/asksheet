"""POST /api/upload — accept a CSV/XLSX and return a session_id + profile."""
from __future__ import annotations

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..session import store
from ..workbook.loader import WorkbookError, load_workbook
from ..workbook.profiler import profile_workbook
from ..workbook.recommendations import recommend_charts
from ..workbook.relationships import detect_relationships

router = APIRouter()


@router.post("/upload")
async def upload(file: UploadFile = File(...)):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Empty file.")

    try:
        sheets = load_workbook(file.filename or "upload", content)
    except WorkbookError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc

    active_sheet = next(iter(sheets))
    profile = profile_workbook(sheets, active_sheet)

    column_roles = {
        sheet_name: {col["name"]: col["role"] for col in sheet_profile["columns"]}
        for sheet_name, sheet_profile in profile["sheets"].items()
    }
    relationships = detect_relationships(sheets, column_roles)
    profile["relationships"] = relationships
    profile["recommended_charts"] = recommend_charts(profile, relationships)

    session = store.create(sheets, profile)

    return {"session_id": session.id, "profile": profile}

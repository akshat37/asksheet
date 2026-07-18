"""Load an uploaded CSV or Excel file into a dict of DataFrames.

Excel uploads are read as complete workbooks (every sheet), not just the first.
CSV uploads produce a single sheet named after the file.
"""
from __future__ import annotations

import io
import os

import pandas as pd


class WorkbookError(ValueError):
    """Raised when an upload cannot be parsed as a workbook."""


def load_workbook(filename: str, content: bytes) -> dict[str, pd.DataFrame]:
    """Return {sheet_name: DataFrame}. Preserves sheet order for Excel."""
    ext = os.path.splitext(filename)[1].lower()
    if ext in (".xlsx", ".xls", ".xlsm"):
        try:
            sheets = pd.read_excel(io.BytesIO(content), sheet_name=None)
        except Exception as exc:  # noqa: BLE001 - surface a clean message
            raise WorkbookError(f"Could not read Excel file: {exc}") from exc
        if not sheets:
            raise WorkbookError("Workbook contains no sheets.")
        return {str(name): df for name, df in sheets.items()}

    if ext == ".csv":
        try:
            df = pd.read_csv(io.BytesIO(content))
        except Exception as exc:  # noqa: BLE001
            raise WorkbookError(f"Could not read CSV file: {exc}") from exc
        name = os.path.splitext(os.path.basename(filename))[0] or "data"
        return {name: df}

    raise WorkbookError(f"Unsupported file type: {ext or '(none)'}. Use .csv or .xlsx.")

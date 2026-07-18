"""Profile a workbook: per-sheet shape, column roles, missing values,
duplicate rows, and a 0-100 data-quality score.

The profile is JSON-serializable and is both returned to the UI and fed to the
LLM as context for code generation.
"""
from __future__ import annotations

from typing import Any

import pandas as pd
from pandas.api import types as ptypes


def infer_role(series: pd.Series, column_name: str) -> str:
    """Classify a column as datetime | numeric | id | categorical."""
    if ptypes.is_datetime64_any_dtype(series):
        return "datetime"

    non_null = series.dropna()
    n = len(non_null)

    if ptypes.is_numeric_dtype(series) and not ptypes.is_bool_dtype(series):
        # High-cardinality integer that looks like a key -> id
        name = column_name.lower()
        looks_like_key = name == "id" or name.endswith("_id") or name.endswith("id")
        if looks_like_key and n and non_null.nunique() == n:
            return "id"
        return "numeric"

    # Object/categorical: unique-per-row strings read as ids
    if n and non_null.nunique() == n and n > 1:
        name = column_name.lower()
        if "id" in name or "key" in name or "code" in name:
            return "id"
    return "categorical"


def profile_sheet(df: pd.DataFrame) -> dict[str, Any]:
    rows, cols = df.shape
    columns: list[dict[str, Any]] = []
    total_cells = rows * cols if rows and cols else 0
    total_missing = 0

    for col in df.columns:
        series = df[col]
        missing = int(series.isna().sum())
        total_missing += missing
        columns.append(
            {
                "name": str(col),
                "dtype": str(series.dtype),
                "role": infer_role(series, str(col)),
                "missing": missing,
                "missing_pct": round(missing / rows * 100, 1) if rows else 0.0,
                "unique": int(series.nunique(dropna=True)),
                "sample": [_json_safe(v) for v in series.dropna().head(3).tolist()],
            }
        )

    duplicate_rows = int(df.duplicated().sum())

    quality = _quality_score(rows, total_cells, total_missing, duplicate_rows)

    return {
        "rows": int(rows),
        "columns_count": int(cols),
        "columns": columns,
        "duplicate_rows": duplicate_rows,
        "quality_score": quality,
    }


def profile_workbook(sheets: dict[str, pd.DataFrame], active_sheet: str) -> dict[str, Any]:
    return {
        "active_sheet": active_sheet,
        "sheet_names": list(sheets.keys()),
        "sheets": {name: profile_sheet(df) for name, df in sheets.items()},
    }


def _quality_score(rows: int, total_cells: int, missing: int, dup_rows: int) -> int:
    """Simple 0-100 score: penalize missing cells and duplicate rows."""
    if total_cells == 0:
        return 0
    missing_ratio = missing / total_cells
    dup_ratio = dup_rows / rows if rows else 0
    score = 100.0 * (1 - missing_ratio) - 100.0 * dup_ratio * 0.5
    return max(0, min(100, round(score)))


def _json_safe(value: Any) -> Any:
    """Coerce numpy/pandas scalars to plain JSON-serializable values."""
    if isinstance(value, (int, float, str, bool)) or value is None:
        return value
    if hasattr(value, "item"):
        try:
            return value.item()
        except Exception:  # noqa: BLE001
            pass
    return str(value)

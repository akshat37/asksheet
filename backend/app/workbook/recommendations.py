"""Heuristic chart recommendations, derived from column roles and detected
cross-sheet relationships. Each recommendation is an editable natural-language
prompt the user can send as-is or tweak before generating.
"""
from __future__ import annotations

from typing import Any

_MAX_SINGLE_PER_SHEET = 2
_MAX_CROSS = 3


def _pick(columns: list[dict[str, Any]], role: str, exclude: str | None = None) -> str | None:
    for col in columns:
        if col["role"] == role and col["name"] != exclude:
            return col["name"]
    return None


def _single_sheet_recommendations(profile: dict[str, Any]) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    for sheet_name, sheet_profile in profile["sheets"].items():
        cols = sheet_profile["columns"]
        numeric = _pick(cols, "numeric")
        categorical = _pick(cols, "categorical")
        datetime_col = _pick(cols, "datetime")
        added = 0

        if numeric and categorical and added < _MAX_SINGLE_PER_SHEET:
            recs.append(
                {
                    "kind": "single",
                    "sheet": sheet_name,
                    "prompt": f"Bar chart of total {numeric} by {categorical} in the {sheet_name} sheet",
                }
            )
            added += 1
        if numeric and datetime_col and added < _MAX_SINGLE_PER_SHEET:
            recs.append(
                {
                    "kind": "single",
                    "sheet": sheet_name,
                    "prompt": f"Line chart of {numeric} over {datetime_col} in the {sheet_name} sheet",
                }
            )
            added += 1
        if not numeric and categorical and added < _MAX_SINGLE_PER_SHEET:
            recs.append(
                {
                    "kind": "single",
                    "sheet": sheet_name,
                    "prompt": f"Bar chart of the count of each {categorical} in the {sheet_name} sheet",
                }
            )
            added += 1
    return recs


def _cross_sheet_recommendations(
    profile: dict[str, Any], relationships: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    recs: list[dict[str, Any]] = []
    for rel in relationships[:_MAX_CROSS]:
        left_cols = profile["sheets"][rel["left_sheet"]]["columns"]
        right_cols = profile["sheets"][rel["right_sheet"]]["columns"]

        numeric_right = _pick(right_cols, "numeric")
        numeric_col = numeric_right or _pick(left_cols, "numeric")
        numeric_sheet = rel["right_sheet"] if numeric_right else rel["left_sheet"]
        if not numeric_col:
            continue

        group_col = _pick(left_cols, "categorical", exclude=rel["left_column"]) or rel["left_column"]

        prompt = (
            f"Join {rel['left_sheet']} and {rel['right_sheet']} on "
            f"{rel['left_column']} = {rel['right_column']}, then show total "
            f"{numeric_col} (from {numeric_sheet}) by {group_col} (from {rel['left_sheet']})"
        )
        recs.append({"kind": "cross", "sheet": None, "prompt": prompt, "relationship": rel})
    return recs


def recommend_charts(
    profile: dict[str, Any], relationships: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    return _single_sheet_recommendations(profile) + _cross_sheet_recommendations(
        profile, relationships
    )

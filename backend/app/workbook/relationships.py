"""Heuristic cross-sheet relationship detection.

For every pair of sheets, candidate join columns are scored on two signals:
  - name similarity (normalized column names match or overlap)
  - value overlap (shared unique values between the two columns)

Cardinality (one-to-one / one-to-many / many-to-one / many-to-many) is derived
from whether each column is unique within its own sheet. Confidence and overlap
are surfaced to the UI so users can review an inferred join before generating a
chart — detection is a heuristic, not a guarantee.
"""
from __future__ import annotations

import re
from itertools import combinations
from typing import Any

import pandas as pd

# Only columns with these roles are considered plausible join keys.
_JOINABLE_ROLES = {"id", "categorical"}

# Minimum combined confidence to surface a relationship at all.
_CONFIDENCE_THRESHOLD = 0.35
# Max relationships returned per sheet pair, sorted by confidence.
_MAX_PER_PAIR = 3

_SUFFIX_RE = re.compile(r"(_id|_key|_code|id|key|code)$")
_NON_ALNUM_RE = re.compile(r"[^a-z0-9]+")


def _normalize_name(name: str) -> str:
    n = name.strip().lower()
    n = _NON_ALNUM_RE.sub("", n)
    n = _SUFFIX_RE.sub("", n)
    return n


def _name_score(a: str, b: str) -> float:
    na, nb = _normalize_name(a), _normalize_name(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    if na in nb or nb in na:
        return 0.6
    return 0.0


def _is_unique(series: pd.Series) -> bool:
    non_null = series.dropna()
    return len(non_null) > 0 and non_null.nunique() == len(non_null)


def _value_overlap(a: pd.Series, b: pd.Series) -> tuple[float, int]:
    """Fraction of the smaller column's unique values also present in the
    other column, and the raw overlap count. Values are stringified so
    int64 vs object dtype mismatches don't hide a real match."""
    set_a = {str(v) for v in a.dropna().unique()}
    set_b = {str(v) for v in b.dropna().unique()}
    if not set_a or not set_b:
        return 0.0, 0
    overlap = set_a & set_b
    smaller = min(len(set_a), len(set_b))
    return (len(overlap) / smaller if smaller else 0.0), len(overlap)


def _cardinality(left_unique: bool, right_unique: bool) -> str:
    if left_unique and right_unique:
        return "one_to_one"
    if left_unique and not right_unique:
        return "one_to_many"
    if not left_unique and right_unique:
        return "many_to_one"
    return "many_to_many"


def detect_relationships(
    sheets: dict[str, pd.DataFrame], column_roles: dict[str, dict[str, str]]
) -> list[dict[str, Any]]:
    """column_roles: {sheet_name: {column_name: role}} from the profiler,
    reused so this module doesn't re-derive roles."""
    sheet_names = list(sheets.keys())
    results: list[dict[str, Any]] = []

    for left_name, right_name in combinations(sheet_names, 2):
        left_df, right_df = sheets[left_name], sheets[right_name]
        left_roles = column_roles.get(left_name, {})
        right_roles = column_roles.get(right_name, {})

        candidates: list[dict[str, Any]] = []
        for left_col in left_df.columns:
            if left_roles.get(str(left_col)) not in _JOINABLE_ROLES:
                continue
            for right_col in right_df.columns:
                if right_roles.get(str(right_col)) not in _JOINABLE_ROLES:
                    continue

                name_score = _name_score(str(left_col), str(right_col))
                overlap, overlap_count = _value_overlap(
                    left_df[left_col], right_df[right_col]
                )
                if overlap <= 0:
                    continue  # name similarity alone isn't evidence of a join

                confidence = round(0.4 * name_score + 0.6 * overlap, 2)
                if confidence < _CONFIDENCE_THRESHOLD:
                    continue

                cardinality = _cardinality(
                    _is_unique(left_df[left_col]), _is_unique(right_df[right_col])
                )
                candidates.append(
                    {
                        "left_sheet": left_name,
                        "left_column": str(left_col),
                        "right_sheet": right_name,
                        "right_column": str(right_col),
                        "cardinality": cardinality,
                        "confidence": confidence,
                        "overlap": round(overlap, 2),
                        "overlap_count": overlap_count,
                    }
                )

        candidates.sort(key=lambda c: c["confidence"], reverse=True)
        results.extend(candidates[:_MAX_PER_PAIR])

    results.sort(key=lambda c: c["confidence"], reverse=True)
    return results

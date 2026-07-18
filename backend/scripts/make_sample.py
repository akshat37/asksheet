"""Generate a small multi-sheet sample workbook for manual testing.

Run from backend/: python scripts/make_sample.py
Writes data/sample.xlsx (sales + regions sheets).
"""
from __future__ import annotations

import os

import pandas as pd

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "data", "sample.xlsx")

sales = pd.DataFrame(
    {
        "order_id": range(1, 13),
        "region": ["North", "South", "East", "West"] * 3,
        "product": ["Widget", "Gadget", "Gizmo"] * 4,
        "amount": [120, 90, 150, 60, 200, 80, 175, 95, 140, 110, 130, 70],
        "ordered_at": pd.date_range("2024-01-01", periods=12, freq="W"),
    }
)

regions = pd.DataFrame(
    {
        "region": ["North", "South", "East", "West"],
        "manager": ["Alice", "Bob", "Carol", "Dan"],
        "target": [1000, 800, 1200, 600],
    }
)


def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with pd.ExcelWriter(OUT) as writer:
        sales.to_excel(writer, sheet_name="sales", index=False)
        regions.to_excel(writer, sheet_name="regions", index=False)
    print(f"Wrote {OUT}")


if __name__ == "__main__":
    main()

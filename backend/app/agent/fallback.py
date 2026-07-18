"""Static chart fallback used when generated code can't be repaired."""
from __future__ import annotations

import base64
import io

import pandas as pd


def static_fallback(df: pd.DataFrame) -> str | None:
    """Best-effort static PNG: plot the first numeric column, or a bar of the
    first categorical column's value counts. Returns a data: URI, or None if
    even this fails."""
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, ax = plt.subplots(figsize=(8, 5))
        numeric = df.select_dtypes(include="number")
        if not numeric.empty:
            numeric.iloc[:, 0].plot(ax=ax)
            ax.set_title(f"{numeric.columns[0]} (static fallback)")
        else:
            counts = df.iloc[:, 0].value_counts().head(20)
            counts.plot(kind="bar", ax=ax)
            ax.set_title(f"{df.columns[0]} counts (static fallback)")
        fig.tight_layout()

        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=100)
        plt.close(fig)
        encoded = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{encoded}"
    except Exception:  # noqa: BLE001 - fallback is best-effort
        return None

import pandas as pd

from app.workbook.profiler import infer_role, profile_sheet, profile_workbook


def test_infer_roles():
    df = pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4],
            "region": ["N", "S", "N", "S"],
            "amount": [10.0, 20.0, 30.0, 40.0],
            "ordered_at": pd.to_datetime(["2024-01-01", "2024-01-02", "2024-01-03", "2024-01-04"]),
        }
    )
    assert infer_role(df["order_id"], "order_id") == "id"
    assert infer_role(df["region"], "region") == "categorical"
    assert infer_role(df["amount"], "amount") == "numeric"
    assert infer_role(df["ordered_at"], "ordered_at") == "datetime"


def test_profile_sheet_counts_missing_and_dupes():
    df = pd.DataFrame(
        {"a": [1, 1, None], "b": ["x", "x", "y"]}
    )
    prof = profile_sheet(df)
    assert prof["rows"] == 3
    assert prof["columns_count"] == 2
    # one missing cell in column a
    a_col = next(c for c in prof["columns"] if c["name"] == "a")
    assert a_col["missing"] == 1
    assert 0 <= prof["quality_score"] <= 100


def test_profile_workbook_shape():
    sheets = {
        "s1": pd.DataFrame({"x": [1, 2]}),
        "s2": pd.DataFrame({"y": ["a", "b"]}),
    }
    prof = profile_workbook(sheets, "s1")
    assert prof["active_sheet"] == "s1"
    assert prof["sheet_names"] == ["s1", "s2"]
    assert set(prof["sheets"]) == {"s1", "s2"}

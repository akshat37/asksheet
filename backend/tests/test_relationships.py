import pandas as pd

from app.workbook.profiler import profile_workbook
from app.workbook.recommendations import recommend_charts
from app.workbook.relationships import detect_relationships


def _sheets():
    sales = pd.DataFrame(
        {
            "order_id": [1, 2, 3, 4, 5, 6],
            "region": ["North", "South", "East", "West", "North", "South"],
            "amount": [120, 90, 150, 60, 200, 80],
        }
    )
    regions = pd.DataFrame(
        {
            "region": ["North", "South", "East", "West"],
            "manager": ["Alice", "Bob", "Carol", "Dan"],
            "target": [1000, 800, 1200, 600],
        }
    )
    return {"sales": sales, "regions": regions}


def _roles(profile):
    return {
        name: {c["name"]: c["role"] for c in sp["columns"]}
        for name, sp in profile["sheets"].items()
    }


def test_detects_region_join_with_high_confidence():
    sheets = _sheets()
    profile = profile_workbook(sheets, "sales")
    rels = detect_relationships(sheets, _roles(profile))

    assert len(rels) >= 1
    top = rels[0]
    assert {top["left_sheet"], top["right_sheet"]} == {"sales", "regions"}
    assert top["left_column"] == "region" and top["right_column"] == "region"
    assert top["confidence"] > 0.9
    assert top["overlap"] == 1.0
    # sales.region repeats -> many side; regions.region is unique -> one side
    assert top["cardinality"] == "many_to_one"


def test_no_relationship_between_unrelated_sheets():
    sheets = {
        "a": pd.DataFrame({"widget_id": [1, 2, 3], "color": ["red", "blue", "green"]}),
        "b": pd.DataFrame({"planet": ["mars", "venus"], "moons": [2, 0]}),
    }
    profile = profile_workbook(sheets, "a")
    rels = detect_relationships(sheets, _roles(profile))
    assert rels == []


def test_recommend_charts_includes_single_and_cross_sheet():
    sheets = _sheets()
    profile = profile_workbook(sheets, "sales")
    rels = detect_relationships(sheets, _roles(profile))
    recs = recommend_charts(profile, rels)

    kinds = {r["kind"] for r in recs}
    assert "single" in kinds
    assert "cross" in kinds
    assert any("sales" in r["prompt"] and "regions" in r["prompt"] for r in recs if r["kind"] == "cross")

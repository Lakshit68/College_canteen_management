"""Unit tests for the rule-based recommendation engine in src/recommendations.py."""

from pathlib import Path
import pandas as pd
import pytest

from src.analytics import get_best_selling_item, get_item_performance
from src.data_loader import load_canteen_data
from src.recommendations import (
    RECOMMENDATION_COLUMNS,
    RECOMMENDATION_DISCLAIMER,
    RecommendationThresholds,
    build_recommendation_report,
    generate_prep_recommendations,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def canteen_df() -> pd.DataFrame:
    """Load the existing project data.csv for recommendation tests."""
    result = load_canteen_data(PROJECT_ROOT / "data.csv")
    assert result.is_valid is True
    assert result.data is not None
    return result.data


def test_recommendations_structure_and_disclaimer(canteen_df: pd.DataFrame) -> None:
    """Every recommendation contains item, observation, suggested_action, reason, and disclaimer."""
    report = build_recommendation_report(canteen_df)
    recs = report["recommendations"]

    assert list(recs.columns) == RECOMMENDATION_COLUMNS
    assert not recs.empty
    for col in ("item", "observation", "suggested_action", "reason"):
        assert recs[col].map(lambda val: isinstance(val, str) and len(val.strip()) > 0).all()

    disclaimer = report["disclaimer"].lower()
    assert "overview data" in disclaimer or "canteen worker" in disclaimer
    assert "not guaranteed" in disclaimer
    assert recs.attrs.get("disclaimer") == RECOMMENDATION_DISCLAIMER


def test_best_selling_item_recommendation_matches_analytics(canteen_df: pd.DataFrame) -> None:
    """Best-selling item highlight matches analytics dynamically without hardcoding."""
    best = get_best_selling_item(canteen_df)
    assert best is not None

    recs = generate_prep_recommendations(canteen_df)
    best_rows = recs[recs["category"] == "Best-Selling Item"]

    assert len(best_rows) == 1
    assert best_rows.iloc[0]["item"] == best["item"]


def test_classifications_match_item_metrics_on_existing_data(canteen_df: pd.DataFrame) -> None:
    """High sales/low leftover, high leftover/reduce prep, and stock review follow rules."""
    cfg = RecommendationThresholds()
    perf = get_item_performance(canteen_df)
    recs = generate_prep_recommendations(canteen_df, thresholds=cfg)

    for _, row in perf.iterrows():
        item_name = str(row["item"])
        avail = float(row["quantity_available"])
        sold = float(row["quantity_sold"])
        leftover_pct = float(row["leftover_percentage"])
        sold_pct = (sold / avail) * 100.0 if avail > 0 else 0.0

        item_cats = set(recs[recs["item"] == item_name]["category"])
        if sold_pct >= cfg.high_sales_pct and leftover_pct <= cfg.low_leftover_pct:
            assert "High Sales & Low Leftover" in item_cats
        elif leftover_pct >= cfg.high_leftover_pct:
            assert "High Leftover – Reduce Prep" in item_cats
        else:
            assert "Moderate Sales & Leftover" in item_cats


def test_configurable_thresholds_control_moderate_and_reduce_prep(canteen_df: pd.DataFrame) -> None:
    """Changing RecommendationThresholds dynamically shifts item classifications."""
    # Narrow low/high leftover bounds so intermediate items fall into Moderate Sales & Leftover.
    moderate_cfg = RecommendationThresholds(
        high_sales_pct=82.0,
        low_leftover_pct=17.0,
        high_leftover_pct=47.0,
    )
    recs_moderate = generate_prep_recommendations(canteen_df, thresholds=moderate_cfg)
    assert "Moderate Sales & Leftover" in set(recs_moderate["category"])
    assert "High Leftover – Reduce Prep" in set(recs_moderate["category"])
    assert "High Sales & Low Leftover" in set(recs_moderate["category"])

    # Tight sell-out threshold and higher min_sell_out_slots suppresses stock review alerts.
    strict_stock_cfg = RecommendationThresholds(
        sell_out_slot_leftover_pct=1.0,
        min_sell_out_slots=4,
    )
    recs_strict = generate_prep_recommendations(canteen_df, thresholds=strict_stock_cfg)
    assert "Review Stock Levels" not in set(recs_strict["category"])


def test_frequent_sell_out_triggers_review_stock_levels(canteen_df: pd.DataFrame) -> None:
    """Items running out or nearly out in multiple slots receive Review Stock Levels."""
    recs = generate_prep_recommendations(canteen_df)
    review_rows = recs[recs["category"] == "Review Stock Levels"]

    assert not review_rows.empty
    for _, row in review_rows.iterrows():
        assert "stock" in row["suggested_action"].lower()


def test_empty_and_zero_available_datasets_handled_safely(canteen_df: pd.DataFrame) -> None:
    """Empty slices and zero-available rows never crash or divide by zero."""
    empty_report = build_recommendation_report(canteen_df.iloc[0:0])
    assert empty_report["recommendations"].empty
    assert list(empty_report["recommendations"].columns) == RECOMMENDATION_COLUMNS
    assert empty_report["best_selling_item"] is None
    assert empty_report["disclaimer"] == RECOMMENDATION_DISCLAIMER

    zero_df = canteen_df.head(1).copy()
    zero_df[["quantity_available", "quantity_sold", "leftover"]] = 0
    zero_recs = generate_prep_recommendations(zero_df)
    assert "Check Stock Entry" in set(zero_recs["category"])

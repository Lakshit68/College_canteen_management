"""Unit tests for the analytics engine in src/analytics.py."""

from pathlib import Path
import pandas as pd
import pytest

from src import analytics, data_loader, recommendations
from src.data_loader import VALID_TIME_SLOTS, load_canteen_data

PROJECT_ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def canteen_df() -> pd.DataFrame:
    """Load the existing project data.csv dynamically for analytics tests."""
    result = load_canteen_data(PROJECT_ROOT / "data.csv")
    assert result.is_valid is True
    assert result.data is not None
    return result.data


def test_modules_importable() -> None:
    """Ensure core modules are discoverable and import cleanly."""
    assert hasattr(data_loader, "load_canteen_data")
    assert hasattr(analytics, "calculate_summary_metrics")
    assert hasattr(recommendations, "generate_prep_recommendations")


def test_required_columns_schema() -> None:
    """Verify expected CSV schema columns are configured."""
    expected = (
        "date",
        "time_slot",
        "item",
        "quantity_available",
        "quantity_sold",
        "leftover",
        "unit_price",
    )
    assert data_loader.REQUIRED_COLUMNS == expected


def test_total_quantities_and_revenue(canteen_df: pd.DataFrame) -> None:
    """Totals and revenue match dynamic calculations from the loaded dataset."""
    expected_available = float(canteen_df["quantity_available"].sum())
    expected_sold = float(canteen_df["quantity_sold"].sum())
    expected_leftover = float(canteen_df["leftover"].sum())
    expected_revenue = float((canteen_df["quantity_sold"] * canteen_df["unit_price"]).sum())
    expected_leftover_pct = (expected_leftover / expected_available) * 100.0

    assert analytics.calculate_total_quantity_available(canteen_df) == pytest.approx(expected_available)
    assert analytics.calculate_total_quantity_sold(canteen_df) == pytest.approx(expected_sold)
    assert analytics.calculate_total_leftover(canteen_df) == pytest.approx(expected_leftover)
    assert analytics.calculate_total_revenue(canteen_df) == pytest.approx(expected_revenue)
    assert analytics.calculate_overall_leftover_percentage(canteen_df) == pytest.approx(
        expected_leftover_pct
    )


def test_item_sales_summary(canteen_df: pd.DataFrame) -> None:
    """Item-wise sales summary aggregates quantities accurately and sorts descending."""
    result = analytics.get_item_sales_summary(canteen_df)
    expected_items = set(canteen_df["item"].unique())

    assert list(result.columns) == ["item", "quantity_available", "quantity_sold"]
    assert set(result["item"]) == expected_items
    assert result["quantity_sold"].is_monotonic_decreasing
    assert float(result["quantity_sold"].sum()) == pytest.approx(
        float(canteen_df["quantity_sold"].sum())
    )

    for _, row in result.iterrows():
        item_rows = canteen_df[canteen_df["item"] == row["item"]]
        assert row["quantity_available"] == pytest.approx(float(item_rows["quantity_available"].sum()))
        assert row["quantity_sold"] == pytest.approx(float(item_rows["quantity_sold"].sum()))


def test_item_revenue_summary(canteen_df: pd.DataFrame) -> None:
    """Item-wise revenue summary computes quantity_sold * unit_price per item."""
    result = analytics.get_item_revenue_summary(canteen_df)

    assert list(result.columns) == ["item", "quantity_sold", "revenue"]
    assert result["revenue"].is_monotonic_decreasing
    assert float(result["revenue"].sum()) == pytest.approx(
        analytics.calculate_total_revenue(canteen_df)
    )

    for _, row in result.iterrows():
        item_rows = canteen_df[canteen_df["item"] == row["item"]]
        expected_rev = float((item_rows["quantity_sold"] * item_rows["unit_price"]).sum())
        assert row["revenue"] == pytest.approx(expected_rev)


def test_item_leftover_summary(canteen_df: pd.DataFrame) -> None:
    """Item-wise leftover summary computes leftover totals and percentages."""
    result = analytics.get_item_leftover_summary(canteen_df)

    assert list(result.columns) == [
        "item",
        "quantity_available",
        "leftover",
        "leftover_percentage",
    ]
    assert result["leftover"].is_monotonic_decreasing

    for _, row in result.iterrows():
        item_rows = canteen_df[canteen_df["item"] == row["item"]]
        avail = float(item_rows["quantity_available"].sum())
        left = float(item_rows["leftover"].sum())
        expected_pct = (left / avail) * 100.0 if avail > 0 else 0.0
        assert row["leftover"] == pytest.approx(left)
        assert row["leftover_percentage"] == pytest.approx(expected_pct)


def test_time_slot_sales_summary(canteen_df: pd.DataFrame) -> None:
    """Time-slot summary aggregates sales, leftovers, and revenue in chronological slot order."""
    result = analytics.get_time_slot_sales_summary(canteen_df)

    assert list(result.columns) == [
        "time_slot",
        "quantity_available",
        "quantity_sold",
        "leftover",
        "revenue",
        "leftover_percentage",
    ]
    expected_order = [slot for slot in VALID_TIME_SLOTS if slot in set(canteen_df["time_slot"])]
    assert list(result["time_slot"]) == expected_order

    for _, row in result.iterrows():
        slot_rows = canteen_df[canteen_df["time_slot"] == row["time_slot"]]
        avail = float(slot_rows["quantity_available"].sum())
        sold = float(slot_rows["quantity_sold"].sum())
        left = float(slot_rows["leftover"].sum())
        rev = float((slot_rows["quantity_sold"] * slot_rows["unit_price"]).sum())
        assert row["quantity_available"] == pytest.approx(avail)
        assert row["quantity_sold"] == pytest.approx(sold)
        assert row["leftover"] == pytest.approx(left)
        assert row["revenue"] == pytest.approx(rev)
        assert row["leftover_percentage"] == pytest.approx((left / avail) * 100.0)


def test_highlights_best_item_highest_leftover_and_peak_slot(canteen_df: pd.DataFrame) -> None:
    """Highlight functions identify top-selling item, highest leftover item, and peak slot."""
    item_sales = canteen_df.groupby("item")["quantity_sold"].sum()
    expected_best_item = str(item_sales.idxmax())
    best = analytics.get_best_selling_item(canteen_df)
    assert best is not None
    assert best["item"] == expected_best_item
    assert best["quantity_sold"] == pytest.approx(float(item_sales.max()))

    item_leftover = canteen_df.groupby("item")["leftover"].sum()
    expected_left_item = str(item_leftover.idxmax())
    highest_left = analytics.get_highest_leftover_item(canteen_df)
    assert highest_left is not None
    assert highest_left["item"] == expected_left_item
    assert highest_left["leftover"] == pytest.approx(float(item_leftover.max()))

    slot_sales = canteen_df.groupby("time_slot")["quantity_sold"].sum()
    expected_peak_slot = str(slot_sales.idxmax())
    peak = analytics.get_peak_sales_time_slot(canteen_df)
    assert peak is not None
    assert peak["time_slot"] == expected_peak_slot
    assert peak["quantity_sold"] == pytest.approx(float(slot_sales.max()))


def test_composite_summary_and_performance_helpers(canteen_df: pd.DataFrame) -> None:
    """Composite functions return consistent KPIs, item performance, and time-slot demand."""
    snapshot = canteen_df.copy(deep=True)
    summary = analytics.calculate_summary_metrics(canteen_df)
    perf = analytics.get_item_performance(canteen_df)
    slot_demand = analytics.get_time_slot_demand(canteen_df)

    assert summary["total_quantity_available"] == pytest.approx(
        analytics.calculate_total_quantity_available(canteen_df)
    )
    assert summary["total_quantity_sold"] == pytest.approx(
        analytics.calculate_total_quantity_sold(canteen_df)
    )
    assert summary["total_leftover"] == pytest.approx(analytics.calculate_total_leftover(canteen_df))
    assert summary["total_revenue"] == pytest.approx(analytics.calculate_total_revenue(canteen_df))
    assert summary["overall_leftover_percentage"] == pytest.approx(
        analytics.calculate_overall_leftover_percentage(canteen_df)
    )
    assert summary["best_selling_item"] == analytics.get_best_selling_item(canteen_df)
    assert summary["highest_leftover_item"] == analytics.get_highest_leftover_item(canteen_df)
    assert summary["peak_sales_time_slot"] == analytics.get_peak_sales_time_slot(canteen_df)

    assert len(perf) == canteen_df["item"].nunique()
    assert float(perf["revenue"].sum()) == pytest.approx(summary["total_revenue"])
    pd.testing.assert_frame_equal(slot_demand, analytics.get_time_slot_sales_summary(canteen_df))
    pd.testing.assert_frame_equal(canteen_df, snapshot)


def test_empty_dataset_handled_safely(canteen_df: pd.DataFrame) -> None:
    """Empty datasets return zeroed metrics, empty DataFrames, and None highlights."""
    empty_df = canteen_df.iloc[0:0]

    assert analytics.calculate_total_quantity_available(empty_df) == 0.0
    assert analytics.calculate_total_quantity_sold(empty_df) == 0.0
    assert analytics.calculate_total_leftover(empty_df) == 0.0
    assert analytics.calculate_total_revenue(empty_df) == 0.0
    assert analytics.calculate_overall_leftover_percentage(empty_df) == 0.0
    assert analytics.get_item_sales_summary(empty_df).empty
    assert analytics.get_item_revenue_summary(empty_df).empty
    assert analytics.get_item_leftover_summary(empty_df).empty
    assert analytics.get_time_slot_sales_summary(empty_df).empty
    assert analytics.get_item_performance(empty_df).empty
    assert analytics.get_best_selling_item(empty_df) is None
    assert analytics.get_highest_leftover_item(empty_df) is None
    assert analytics.get_peak_sales_time_slot(empty_df) is None


def test_zero_quantity_available_division_by_zero_handled_safely(canteen_df: pd.DataFrame) -> None:
    """Zero quantity_available never raises ZeroDivisionError or produces NaN/inf."""
    zero_df = canteen_df.head(1).copy()
    zero_df[["quantity_available", "quantity_sold", "leftover"]] = 0

    assert analytics.calculate_overall_leftover_percentage(zero_df) == 0.0
    assert analytics.get_item_leftover_summary(zero_df).iloc[0]["leftover_percentage"] == 0.0
    assert analytics.get_time_slot_sales_summary(zero_df).iloc[0]["leftover_percentage"] == 0.0
    assert analytics.get_item_performance(zero_df).iloc[0]["leftover_percentage"] == 0.0

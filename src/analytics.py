"""Sales, waste, and time-slot demand analytics helpers."""

from typing import Any, Dict, Optional

import numpy as np
import pandas as pd

from src.data_loader import VALID_TIME_SLOTS



def _safe_leftover_percentage(leftover: pd.Series, available: pd.Series) -> pd.Series:
    """Compute (leftover / available) * 100 safely, returning 0.0 when available is 0."""
    avail_float = available.astype(float)
    left_float = leftover.astype(float)
    pct = np.where(avail_float > 0, (left_float / avail_float) * 100.0, 0.0)
    return pd.Series(pct, index=available.index, dtype="float64")


def _compute_row_revenue(df: pd.DataFrame) -> pd.Series:
    """Compute row-level revenue using quantity_sold * unit_price."""
    return df["quantity_sold"].astype(float) * df["unit_price"].astype(float)


def calculate_total_quantity_available(df: pd.DataFrame) -> float:
    """Return total quantity available across all records."""
    if df.empty:
        return 0.0
    return float(df["quantity_available"].sum())


def calculate_total_quantity_sold(df: pd.DataFrame) -> float:
    """Return total quantity sold across all records."""
    if df.empty:
        return 0.0
    return float(df["quantity_sold"].sum())


def calculate_total_leftover(df: pd.DataFrame) -> float:
    """Return total leftover quantity across all records."""
    if df.empty:
        return 0.0
    return float(df["leftover"].sum())


def calculate_total_revenue(df: pd.DataFrame) -> float:
    """Return total revenue across all records (sum of quantity_sold * unit_price)."""
    if df.empty:
        return 0.0
    return float(_compute_row_revenue(df).sum())


def calculate_overall_leftover_percentage(df: pd.DataFrame) -> float:
    """Return overall leftover percentage: (total_leftover / total_available) * 100."""
    total_available = calculate_total_quantity_available(df)
    if total_available <= 0:
        return 0.0
    total_leftover = calculate_total_leftover(df)
    return float((total_leftover / total_available) * 100.0)


def get_item_sales_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate total available and sold quantities per food item."""
    columns = ["item", "quantity_available", "quantity_sold"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    summary = (
        df.groupby("item", as_index=False)
        .agg(
            quantity_available=("quantity_available", "sum"),
            quantity_sold=("quantity_sold", "sum"),
        )
        .sort_values(by=["quantity_sold", "item"], ascending=[False, True])
        .reset_index(drop=True)
    )
    return summary


def get_item_revenue_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate total sold quantity and revenue per food item."""
    columns = ["item", "quantity_sold", "revenue"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    working = df.assign(_revenue=_compute_row_revenue(df))
    summary = (
        working.groupby("item", as_index=False)
        .agg(
            quantity_sold=("quantity_sold", "sum"),
            revenue=("_revenue", "sum"),
        )
        .sort_values(by=["revenue", "item"], ascending=[False, True])
        .reset_index(drop=True)
    )
    return summary


def get_item_leftover_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate leftover quantities and leftover percentages per food item."""
    columns = ["item", "quantity_available", "leftover", "leftover_percentage"]
    if df.empty:
        return pd.DataFrame(columns=columns)

    summary = (
        df.groupby("item", as_index=False)
        .agg(
            quantity_available=("quantity_available", "sum"),
            leftover=("leftover", "sum"),
        )
    )
    summary["leftover_percentage"] = _safe_leftover_percentage(
        summary["leftover"], summary["quantity_available"]
    )
    summary = summary.sort_values(by=["leftover", "item"], ascending=[False, True]).reset_index(
        drop=True
    )
    return summary


def get_time_slot_sales_summary(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate sales, leftovers, revenue, and leftover percentage by time slot."""
    columns = [
        "time_slot",
        "quantity_available",
        "quantity_sold",
        "leftover",
        "revenue",
        "leftover_percentage",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    working = df.assign(_revenue=_compute_row_revenue(df))
    summary = working.groupby("time_slot", as_index=False).agg(
        quantity_available=("quantity_available", "sum"),
        quantity_sold=("quantity_sold", "sum"),
        leftover=("leftover", "sum"),
        revenue=("_revenue", "sum"),
    )
    summary["leftover_percentage"] = _safe_leftover_percentage(
        summary["leftover"], summary["quantity_available"]
    )

    slot_rank = {slot: idx for idx, slot in enumerate(VALID_TIME_SLOTS)}
    summary["_slot_order"] = summary["time_slot"].map(
        lambda slot: (slot_rank.get(slot, len(VALID_TIME_SLOTS)), str(slot))
    )
    summary = (
        summary.sort_values(by="_slot_order", ascending=True)
        .drop(columns=["_slot_order"])
        .reset_index(drop=True)
    )
    return summary


def get_best_selling_item(df: pd.DataFrame) -> Optional[Dict[str, Any]]:
    """Return the food item with the highest total quantity sold, or None if empty."""
    summary = get_item_sales_summary(df)
    if summary.empty:
        return None
    top_row = summary.iloc[0]
    return {
        "item": str(top_row["item"]),
        "quantity_sold": float(top_row["quantity_sold"]),
    }


def get_highest_leftover_item(df: pd.DataFrame) -> Optional[Dict[str, Any]]:
    """Return the food item with the highest total leftover quantity, or None if empty."""
    summary = get_item_leftover_summary(df)
    if summary.empty:
        return None
    top_row = summary.iloc[0]
    return {
        "item": str(top_row["item"]),
        "leftover": float(top_row["leftover"]),
        "leftover_percentage": float(top_row["leftover_percentage"]),
    }


def get_peak_sales_time_slot(df: pd.DataFrame) -> Optional[Dict[str, Any]]:
    """Return the time slot with the highest total quantity sold, or None if empty."""
    summary = get_time_slot_sales_summary(df)
    if summary.empty:
        return None
    top_row = summary.sort_values(
        by=["quantity_sold", "time_slot"], ascending=[False, True]
    ).iloc[0]
    return {
        "time_slot": str(top_row["time_slot"]),
        "quantity_sold": float(top_row["quantity_sold"]),
        "revenue": float(top_row["revenue"]),
    }


def get_item_performance(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate available, sold, leftover, revenue, and leftover percentage per item."""
    columns = [
        "item",
        "quantity_available",
        "quantity_sold",
        "leftover",
        "revenue",
        "leftover_percentage",
    ]
    if df.empty:
        return pd.DataFrame(columns=columns)

    working = df.assign(_revenue=_compute_row_revenue(df))
    summary = working.groupby("item", as_index=False).agg(
        quantity_available=("quantity_available", "sum"),
        quantity_sold=("quantity_sold", "sum"),
        leftover=("leftover", "sum"),
        revenue=("_revenue", "sum"),
    )
    summary["leftover_percentage"] = _safe_leftover_percentage(
        summary["leftover"], summary["quantity_available"]
    )
    summary = summary.sort_values(by=["quantity_sold", "item"], ascending=[False, True]).reset_index(
        drop=True
    )
    return summary


def get_time_slot_demand(df: pd.DataFrame) -> pd.DataFrame:
    """Aggregate demand, revenue, and leftovers across time slots."""
    return get_time_slot_sales_summary(df)


def calculate_summary_metrics(df: pd.DataFrame) -> Dict[str, Any]:
    """Compute high-level sales, revenue, leftover, and highlight KPIs."""
    return {
        "total_quantity_available": calculate_total_quantity_available(df),
        "total_quantity_sold": calculate_total_quantity_sold(df),
        "total_leftover": calculate_total_leftover(df),
        "total_revenue": calculate_total_revenue(df),
        "overall_leftover_percentage": calculate_overall_leftover_percentage(df),
        "best_selling_item": get_best_selling_item(df),
        "highest_leftover_item": get_highest_leftover_item(df),
        "peak_sales_time_slot": get_peak_sales_time_slot(df),
    }

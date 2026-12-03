"""Rule-based food preparation recommendation helpers for canteen operations."""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

import pandas as pd

from src.analytics import get_best_selling_item, get_item_performance
from src.data_loader import VALID_TIME_SLOTS

RECOMMENDATION_DISCLAIMER = (
    "Note: These recommendations are calculated solely from the available overview data provided "
    "by the canteen worker using simple rules. They are meant as helpful guidance for planning "
    "and are not guaranteed predictions of future daily demand."
)

RECOMMENDATION_COLUMNS: List[str] = [
    "item",
    "category",
    "observation",
    "suggested_action",
    "reason",
]


@dataclass(frozen=True)
class RecommendationThresholds:
    """Configurable percentage and count thresholds for rule-based guidance."""

    high_sales_pct: float = 75.0
    low_leftover_pct: float = 20.0
    high_leftover_pct: float = 35.0
    sell_out_slot_leftover_pct: float = 15.0
    min_sell_out_slots: int = 2


def _format_qty(value: float) -> str:
    """Format whole numbers cleanly without trailing .0 for readable messages."""
    if float(value).is_integer():
        return str(int(value))
    return f"{value:.1f}"


def _find_low_stock_slots(
    df: pd.DataFrame, item_name: str, slot_leftover_threshold_pct: float
) -> List[str]:
    """Return time slots where an item sold out or finished with very low leftovers."""
    item_rows = df[df["item"] == item_name]
    low_slots: List[str] = []
    for _, row in item_rows.iterrows():
        avail = float(row["quantity_available"])
        left = float(row["leftover"])
        if avail <= 0:
            continue
        slot_leftover_pct = (left / avail) * 100.0
        if left == 0 or slot_leftover_pct <= slot_leftover_threshold_pct:
            low_slots.append(str(row["time_slot"]))
    return low_slots


def generate_prep_recommendations(
    df: pd.DataFrame,
    thresholds: Optional[RecommendationThresholds] = None,
) -> pd.DataFrame:
    """Produce plain-language food preparation recommendations from analytics.

    Args:
        df: Validated canteen DataFrame.
        thresholds: Optional configurable thresholds overriding defaults.

    Returns:
        DataFrame with columns: item, category, observation, suggested_action, reason.
    """
    if df.empty:
        return pd.DataFrame(columns=RECOMMENDATION_COLUMNS)

    cfg = thresholds or RecommendationThresholds()
    item_perf = get_item_performance(df)
    best_seller = get_best_selling_item(df)
    records: List[Dict[str, str]] = []

    # 1. Highlight the overall best-selling item.
    if best_seller is not None:
        best_name = best_seller["item"]
        best_sold = best_seller["quantity_sold"]
        records.append(
            {
                "item": best_name,
                "category": "Best-Selling Item",
                "observation": (
                    f"{best_name} is the highest-selling item in this data with "
                    f"{_format_qty(best_sold)} units sold."
                ),
                "suggested_action": (
                    f"Keep enough ingredients ready for {best_name}, especially during busy hours."
                ),
                "reason": (
                    f"Customers bought {best_name} more than any other item in the available records."
                ),
            }
        )

    # 2. Evaluate every item against sales, leftover, and sell-out rules.
    for _, row in item_perf.iterrows():
        item_name = str(row["item"])
        available = float(row["quantity_available"])
        sold = float(row["quantity_sold"])
        leftover = float(row["leftover"])
        leftover_pct = float(row["leftover_percentage"])
        sold_pct = (sold / available) * 100.0 if available > 0 else 0.0

        if available <= 0:
            records.append(
                {
                    "item": item_name,
                    "category": "Check Stock Entry",
                    "observation": f"{item_name} has 0 available quantity recorded.",
                    "suggested_action": f"Check the daily stock record for {item_name}.",
                    "reason": (
                        "Without available stock counts, it is not possible to judge demand or waste."
                    ),
                }
            )
            continue

        if sold_pct >= cfg.high_sales_pct and leftover_pct <= cfg.low_leftover_pct:
            records.append(
                {
                    "item": item_name,
                    "category": "High Sales & Low Leftover",
                    "observation": (
                        f"{item_name} sold well ({_format_qty(sold)} of {_format_qty(available)} "
                        f"sold, only {leftover_pct:.1f}% leftover)."
                    ),
                    "suggested_action": (
                        f"Maintain current preparation for {item_name} or prepare a few extra units "
                        "during peak hours."
                    ),
                    "reason": (
                        f"Most prepared units of {item_name} ({sold_pct:.1f}%) were bought, leaving "
                        "very little waste."
                    ),
                }
            )
        elif leftover_pct >= cfg.high_leftover_pct:
            records.append(
                {
                    "item": item_name,
                    "category": "High Leftover – Reduce Prep",
                    "observation": (
                        f"{item_name} had a high leftover rate ({_format_qty(leftover)} of "
                        f"{_format_qty(available)} unsold, or {leftover_pct:.1f}% leftover)."
                    ),
                    "suggested_action": (
                        f"Reduce the prepared quantity for {item_name}, especially in slower time slots."
                    ),
                    "reason": (
                        f"More than {cfg.high_leftover_pct:.0f}% of prepared {item_name} went unsold, "
                        "which increases daily food waste."
                    ),
                }
            )
        else:
            records.append(
                {
                    "item": item_name,
                    "category": "Moderate Sales & Leftover",
                    "observation": (
                        f"{item_name} had moderate sales ({_format_qty(sold)} of "
                        f"{_format_qty(available)} sold, {leftover_pct:.1f}% leftover)."
                    ),
                    "suggested_action": (
                        f"Keep preparation steady for {item_name} and watch demand across time slots "
                        "before making big changes."
                    ),
                    "reason": (
                        f"Sales ({sold_pct:.1f}%) and leftovers ({leftover_pct:.1f}%) fall in a middle "
                        "range without extreme shortage or waste."
                    ),
                }
            )

        # 3. Flag items that sell out or run very low across multiple time slots.
        low_slots = _find_low_stock_slots(df, item_name, cfg.sell_out_slot_leftover_pct)
        if len(low_slots) >= cfg.min_sell_out_slots:
            slot_rank = {slot: idx for idx, slot in enumerate(VALID_TIME_SLOTS)}
            unique_slots = sorted(
                set(low_slots),
                key=lambda slot: (slot_rank.get(slot, len(VALID_TIME_SLOTS)), slot),
            )
            slot_list = ", ".join(unique_slots)
            records.append(
                {
                    "item": item_name,
                    "category": "Review Stock Levels",
                    "observation": (
                        f"{item_name} sold out or dropped to very low stock in {len(low_slots)} "
                        f"record(s) across time slot(s): {slot_list}."
                    ),
                    "suggested_action": (
                        f"Review stock levels for {item_name} ahead of {slot_list} to avoid "
                        "running out early."
                    ),
                    "reason": (
                        f"Repeatedly finishing with {cfg.sell_out_slot_leftover_pct:.0f}% or less "
                        "leftover suggests customer demand is close to full stock in those slots."
                    ),
                }
            )

    result_df = pd.DataFrame(records, columns=RECOMMENDATION_COLUMNS)
    result_df.attrs["disclaimer"] = RECOMMENDATION_DISCLAIMER
    return result_df


def build_recommendation_report(
    df: pd.DataFrame,
    thresholds: Optional[RecommendationThresholds] = None,
) -> Dict[str, Any]:
    """Return recommendations together with the overview-data disclaimer."""
    recommendations_df = generate_prep_recommendations(df, thresholds=thresholds)
    return {
        "recommendations": recommendations_df,
        "disclaimer": RECOMMENDATION_DISCLAIMER,
        "best_selling_item": get_best_selling_item(df),
    }

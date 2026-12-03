"""College Canteen Demand & Waste Management Dashboard."""

import html
from pathlib import Path
from typing import Dict, List, Optional

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

from src.analytics import (
    calculate_summary_metrics,
    get_best_selling_item,
    get_highest_leftover_item,
    get_item_leftover_summary,
    get_item_performance,
    get_item_revenue_summary,
    get_item_sales_summary,
    get_peak_sales_time_slot,
    get_time_slot_sales_summary,
)
from src.data_loader import REQUIRED_COLUMNS, VALID_TIME_SLOTS, ValidationResult, load_canteen_data
from src.recommendations import (
    RecommendationThresholds,
    build_recommendation_report,
)

DEFAULT_DATA_PATH = Path(__file__).resolve().parent / "data.csv"

NAV_SECTIONS = (
    "Overview",
    "Sales Analytics",
    "Leftover Analysis",
    "Time Slot Analysis",
    "Recommendations",
    "Data Explorer",
)

ACCENT_STYLES: Dict[str, Dict[str, str]] = {
    "positive": {
        "border": "#16A34A",
        "bg": "#F0FDF4",
        "value": "#15803D",
        "badge_bg": "#DCFCE7",
        "badge_text": "#166534",
    },
    "warning": {
        "border": "#EA580C",
        "bg": "#FFF7ED",
        "value": "#C2410C",
        "badge_bg": "#FFEDD5",
        "badge_text": "#9A3412",
    },
    "danger": {
        "border": "#DC2626",
        "bg": "#FEF2F2",
        "value": "#B91C1C",
        "badge_bg": "#FEE2E2",
        "badge_text": "#991B1B",
    },
    "neutral": {
        "border": "#CBD5E1",
        "bg": "#FFFFFF",
        "value": "#0F172A",
        "badge_bg": "#F1F5F9",
        "badge_text": "#334155",
    },
}


def format_indian_digits(integer_part: int) -> str:
    """Format a non-negative integer string using Indian comma grouping (XX,XX,XXX)."""
    digits = str(integer_part)
    if len(digits) <= 3:
        return digits
    last_three = digits[-3:]
    rest = digits[:-3]
    groups: List[str] = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    return ",".join(reversed(groups)) + "," + last_three


def format_inr(amount: float) -> str:
    """Format a numeric amount in Indian Rupees (₹)."""
    sign = "-" if amount < 0 else ""
    rounded = round(abs(float(amount)), 2)
    if rounded.is_integer():
        return f"{sign}₹{format_indian_digits(int(rounded))}"
    whole_str, frac_str = f"{rounded:.2f}".split(".")
    return f"{sign}₹{format_indian_digits(int(whole_str))}.{frac_str}"


def format_qty(value: float) -> str:
    """Format quantity values cleanly without redundant .0."""
    num = float(value)
    if num.is_integer():
        return format_indian_digits(int(num)) if num >= 0 else f"-{format_indian_digits(abs(int(num)))}"
    return f"{num:,.1f}"


def inject_custom_css() -> None:
    """Apply clean light-theme styling and KPI card styles."""
    st.markdown(
        """
<style>
.stApp {
    background-color: #F8FAFC;
    color: #1E293B;
}
[data-testid="stSidebar"] {
    background-color: #FFFFFF;
    border-right: 1px solid #E2E8F0;
}
.block-container {
    padding-top: 1.5rem;
    padding-bottom: 2.5rem;
}
.dashboard-header {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-left: 5px solid #16A34A;
    border-radius: 10px;
    padding: 1.1rem 1.4rem;
    margin-bottom: 1rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.dashboard-title {
    margin: 0;
    font-size: 1.85rem;
    font-weight: 700;
    color: #0F172A;
    line-height: 1.25;
}
.dashboard-subtitle {
    margin: 0.35rem 0 0 0;
    font-size: 1rem;
    color: #475569;
}
.kpi-card {
    border-radius: 10px;
    padding: 1rem 1.1rem;
    border: 1px solid #E2E8F0;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    height: 100%;
    margin-bottom: 0.75rem;
}
.kpi-label {
    font-size: 0.82rem;
    font-weight: 600;
    text-transform: uppercase;
    letter-spacing: 0.03em;
    color: #475569;
    margin-bottom: 0.35rem;
}
.kpi-value {
    font-size: 1.6rem;
    font-weight: 700;
    line-height: 1.2;
    margin-bottom: 0.25rem;
}
.kpi-sub {
    font-size: 0.84rem;
    color: #64748B;
}
.rec-card {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 10px;
    padding: 1rem 1.2rem;
    margin-bottom: 0.85rem;
    box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
.rec-badge {
    display: inline-block;
    padding: 0.2rem 0.6rem;
    border-radius: 999px;
    font-size: 0.78rem;
    font-weight: 600;
    margin-left: 0.5rem;
    vertical-align: middle;
}
.rec-row {
    margin: 0.35rem 0;
    font-size: 0.94rem;
    color: #334155;
    line-height: 1.45;
}
</style>
        """,
        unsafe_allow_html=True,
    )


def render_kpi_card(
    label: str,
    value: str,
    subtitle: str = "",
    accent: str = "neutral",
) -> None:
    """Render a styled KPI card with safe HTML escaping."""
    style = ACCENT_STYLES.get(accent, ACCENT_STYLES["neutral"])
    safe_label = html.escape(label)
    safe_value = html.escape(value)
    safe_sub = html.escape(subtitle)
    sub_html = f'<div class="kpi-sub">{safe_sub}</div>' if safe_sub else ""

    st.markdown(
        f'<div class="kpi-card" style="background-color:{style["bg"]};'
        f'border-top:4px solid {style["border"]};">'
        f'<div class="kpi-label">{safe_label}</div>'
        f'<div class="kpi-value" style="color:{style["value"]};">{safe_value}</div>'
        f'{sub_html}'
        f"</div>",
        unsafe_allow_html=True,
    )


def apply_base_chart_layout(fig: go.Figure, height: int = 380) -> go.Figure:
    """Apply consistent clean light-theme formatting to Plotly figures."""
    fig.update_layout(
        template="plotly_white",
        height=height,
        paper_bgcolor="#FFFFFF",
        plot_bgcolor="#FFFFFF",
        font=dict(color="#1E293B", size=13),
        margin=dict(l=20, r=20, t=48, b=20),
        legend=dict(orientation="h", yanchor="bottom", y=1.02, xanchor="right", x=1),
    )
    fig.update_xaxes(showgrid=False, linecolor="#CBD5E1")
    fig.update_yaxes(gridcolor="#E2E8F0", zerolinecolor="#CBD5E1")
    return fig


def load_active_dataset() -> Optional[pd.DataFrame]:
    """Render sidebar data-source controls and return the validated DataFrame."""
    st.sidebar.markdown("### Data Source")
    source_choice = st.sidebar.radio(
        "Choose dataset",
        options=("Demonstration Dataset (data.csv)", "Upload CSV File"),
        label_visibility="collapsed",
    )

    is_demo = source_choice == "Demonstration Dataset (data.csv)"
    result: Optional[ValidationResult] = None

    if is_demo:
        result = load_canteen_data(DEFAULT_DATA_PATH)
        st.session_state["using_demo_data"] = True
        st.session_state["uploaded_filename"] = None
    else:
        uploaded_file = st.sidebar.file_uploader(
            "Upload daily canteen CSV",
            type=["csv"],
            help=f"Required columns: {', '.join(REQUIRED_COLUMNS)}",
        )
        if uploaded_file is None:
            st.info(
                "Upload a CSV file in the sidebar to analyze your own records, "
                "or switch back to the Demonstration Dataset."
            )
            st.caption(f"Required columns: `{', '.join(REQUIRED_COLUMNS)}`")
            return None
        result = load_canteen_data(uploaded_file)
        st.session_state["using_demo_data"] = False
        st.session_state["uploaded_filename"] = getattr(uploaded_file, "name", "uploaded.csv")

    if not result.is_valid or result.data is None:
        st.error("Invalid CSV dataset. Analytics are paused until the errors below are fixed:")
        for err in result.errors:
            st.error(err)
        st.info(
            f"Required columns: `{', '.join(REQUIRED_COLUMNS)}` | "
            f"Allowed time slots: `{', '.join(VALID_TIME_SLOTS)}` | "
            "Date format: `YYYY-MM-DD`"
        )
        return None

    return result.data


def _reset_filter_state(
    available_dates: List[str],
    available_items: List[str],
    available_slots: List[str],
) -> None:
    """Reset sidebar filter selections in session state to include all available values."""
    st.session_state["filter_dates"] = list(available_dates)
    st.session_state["filter_items"] = list(available_items)
    st.session_state["filter_slots"] = list(available_slots)


def apply_sidebar_filters(df: pd.DataFrame) -> pd.DataFrame:
    """Render dynamic sidebar filters with Reset Filters and return the filtered DataFrame."""
    st.sidebar.markdown("### Filters")

    available_dates = sorted(df["date"].dt.strftime("%Y-%m-%d").unique().tolist())
    available_items = sorted(df["item"].unique().tolist())
    slot_rank = {slot: idx for idx, slot in enumerate(VALID_TIME_SLOTS)}
    available_slots = sorted(
        df["time_slot"].unique().tolist(),
        key=lambda slot: (slot_rank.get(slot, len(VALID_TIME_SLOTS)), str(slot)),
    )

    dataset_signature = (
        tuple(available_dates),
        tuple(available_items),
        tuple(available_slots),
    )
    if st.session_state.get("dataset_filter_signature") != dataset_signature:
        _reset_filter_state(available_dates, available_items, available_slots)
        st.session_state["dataset_filter_signature"] = dataset_signature
    else:
        st.session_state["filter_dates"] = [
            val for val in st.session_state.get("filter_dates", available_dates)
            if val in available_dates
        ]
        st.session_state["filter_items"] = [
            val for val in st.session_state.get("filter_items", available_items)
            if val in available_items
        ]
        st.session_state["filter_slots"] = [
            val for val in st.session_state.get("filter_slots", available_slots)
            if val in available_slots
        ]

    selected_dates = st.sidebar.multiselect(
        "Date",
        options=available_dates,
        key="filter_dates",
    )
    selected_items = st.sidebar.multiselect(
        "Food Item",
        options=available_items,
        key="filter_items",
    )
    selected_slots = st.sidebar.multiselect(
        "Time Slot",
        options=available_slots,
        key="filter_slots",
    )

    st.sidebar.button(
        "Reset Filters",
        on_click=_reset_filter_state,
        args=(available_dates, available_items, available_slots),
        width="stretch",
    )

    date_strs = df["date"].dt.strftime("%Y-%m-%d")
    mask = (
        date_strs.isin(selected_dates)
        & df["item"].isin(selected_items)
        & df["time_slot"].isin(selected_slots)
    )
    return df.loc[mask].copy()


def render_overview_section(df: pd.DataFrame) -> None:
    """Section A: Executive KPI overview and sold vs. leftover comparison."""
    st.subheader("Overview")
    summary = calculate_summary_metrics(df)

    leftover_pct = summary["overall_leftover_percentage"]
    leftover_accent = (
        "danger" if leftover_pct >= 35.0 else ("warning" if leftover_pct >= 20.0 else "positive")
    )

    col1, col2, col3, col4, col5 = st.columns(5)
    with col1:
        render_kpi_card(
            "Total Available",
            format_qty(summary["total_quantity_available"]),
            "Prepared units",
            accent="neutral",
        )
    with col2:
        render_kpi_card(
            "Total Sold",
            format_qty(summary["total_quantity_sold"]),
            "Units purchased",
            accent="positive",
        )
    with col3:
        render_kpi_card(
            "Total Leftovers",
            format_qty(summary["total_leftover"]),
            "Unsold units",
            accent="warning" if summary["total_leftover"] > 0 else "positive",
        )
    with col4:
        render_kpi_card(
            "Total Revenue",
            format_inr(summary["total_revenue"]),
            "Gross sales value",
            accent="positive",
        )
    with col5:
        render_kpi_card(
            "Overall Leftover %",
            f"{leftover_pct:.1f}%",
            "Share of stock unsold",
            accent=leftover_accent,
        )

    best_item = summary["best_selling_item"]
    highest_left = summary["highest_leftover_item"]
    peak_slot = summary["peak_sales_time_slot"]

    h1, h2, h3 = st.columns(3)
    with h1:
        render_kpi_card(
            "Best-Selling Item",
            best_item["item"] if best_item else "—",
            f"{format_qty(best_item['quantity_sold'])} units sold" if best_item else "",
            accent="positive",
        )
    with h2:
        render_kpi_card(
            "Highest Leftover Item",
            highest_left["item"] if highest_left else "—",
            (
                f"{format_qty(highest_left['leftover'])} left ({highest_left['leftover_percentage']:.1f}%)"
                if highest_left
                else ""
            ),
            accent="warning",
        )
    with h3:
        render_kpi_card(
            "Peak Demand Time Slot",
            peak_slot["time_slot"] if peak_slot else "—",
            (
                f"{format_qty(peak_slot['quantity_sold'])} sold · {format_inr(peak_slot['revenue'])}"
                if peak_slot
                else ""
            ),
            accent="positive",
        )

    item_perf = get_item_performance(df)
    melted = item_perf.melt(
        id_vars="item",
        value_vars=["quantity_sold", "leftover"],
        var_name="Metric",
        value_name="Units",
    )
    melted["Metric"] = melted["Metric"].map(
        {"quantity_sold": "Quantity Sold", "leftover": "Leftover"}
    )
    fig = px.bar(
        melted,
        x="item",
        y="Units",
        color="Metric",
        barmode="group",
        title="Sold vs. Leftover Units by Food Item",
        color_discrete_map={"Quantity Sold": "#16A34A", "Leftover": "#EA580C"},
        labels={"item": "Food Item", "Units": "Units"},
    )
    apply_base_chart_layout(fig, height=390)
    st.plotly_chart(fig, use_container_width=True)


def render_sales_analytics_section(df: pd.DataFrame) -> None:
    """Section B: Item-wise sales and revenue analytics."""
    st.subheader("Sales Analytics")
    sales_df = get_item_sales_summary(df)
    revenue_df = get_item_revenue_summary(df)
    best_item = get_best_selling_item(df)
    total_revenue = float(revenue_df["revenue"].sum()) if not revenue_df.empty else 0.0
    top_rev_row = revenue_df.iloc[0] if not revenue_df.empty else None

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card(
            "Best-Selling Food Item",
            best_item["item"] if best_item else "—",
            f"{format_qty(best_item['quantity_sold'])} units sold" if best_item else "",
            accent="positive",
        )
    with c2:
        render_kpi_card(
            "Top Revenue Item",
            str(top_rev_row["item"]) if top_rev_row is not None else "—",
            format_inr(float(top_rev_row["revenue"])) if top_rev_row is not None else "",
            accent="positive",
        )
    with c3:
        render_kpi_card(
            "Filtered Total Revenue",
            format_inr(total_revenue),
            f"Across {len(sales_df)} food item(s)",
            accent="neutral",
        )

    left_col, right_col = st.columns(2)
    with left_col:
        fig_sales = px.bar(
            sales_df,
            x="item",
            y="quantity_sold",
            text="quantity_sold",
            title="Item-Wise Quantity Sold",
            color="quantity_sold",
            color_continuous_scale=["#BBF7D0", "#16A34A"],
            labels={"item": "Food Item", "quantity_sold": "Units Sold"},
        )
        fig_sales.update_traces(textposition="outside")
        fig_sales.update_coloraxes(showscale=False)
        apply_base_chart_layout(fig_sales, height=390)
        st.plotly_chart(fig_sales, use_container_width=True)

    with right_col:
        rev_plot = revenue_df.copy()
        rev_plot["revenue_label"] = rev_plot["revenue"].map(format_inr)
        fig_rev = px.bar(
            rev_plot,
            x="item",
            y="revenue",
            text="revenue_label",
            custom_data=["revenue_label"],
            title="Item-Wise Revenue (₹)",
            color="revenue",
            color_continuous_scale=["#A7F3D0", "#047857"],
            labels={"item": "Food Item", "revenue": "Revenue (₹)"},
        )
        fig_rev.update_traces(
            textposition="outside",
            hovertemplate="<b>%{x}</b><br>Revenue: %{customdata[0]}<extra></extra>",
        )
        fig_rev.update_coloraxes(showscale=False)
        apply_base_chart_layout(fig_rev, height=390)
        st.plotly_chart(fig_rev, use_container_width=True)

    merged = sales_df.merge(revenue_df[["item", "revenue"]], on="item", how="left")
    merged["revenue"] = merged["revenue"].map(format_inr)
    merged = merged.rename(
        columns={
            "item": "Food Item",
            "quantity_available": "Available",
            "quantity_sold": "Sold",
            "revenue": "Revenue",
        }
    )
    st.dataframe(merged, width="stretch", hide_index=True)


def render_leftover_analysis_section(df: pd.DataFrame) -> None:
    """Section C: Leftover quantities, leftover percentages, and waste warnings."""
    st.subheader("Leftover Analysis")
    leftover_df = get_item_leftover_summary(df)
    highest_left = get_highest_leftover_item(df)
    summary = calculate_summary_metrics(df)

    thresholds = RecommendationThresholds()
    high_waste_items = leftover_df[
        leftover_df["leftover_percentage"] >= thresholds.high_leftover_pct
    ]

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card(
            "Highest Leftover Item",
            highest_left["item"] if highest_left else "—",
            (
                f"{format_qty(highest_left['leftover'])} unsold ({highest_left['leftover_percentage']:.1f}%)"
                if highest_left
                else ""
            ),
            accent="danger",
        )
    with c2:
        render_kpi_card(
            "Total Leftover Units",
            format_qty(summary["total_leftover"]),
            f"Out of {format_qty(summary['total_quantity_available'])} available",
            accent="warning",
        )
    with c3:
        pct = summary["overall_leftover_percentage"]
        render_kpi_card(
            "Overall Leftover %",
            f"{pct:.1f}%",
            f"Warning threshold: {thresholds.high_leftover_pct:.0f}%",
            accent="danger" if pct >= thresholds.high_leftover_pct else "warning",
        )

    if not high_waste_items.empty:
        flagged = ", ".join(
            f"{row['item']} ({row['leftover_percentage']:.1f}%)"
            for _, row in high_waste_items.iterrows()
        )
        st.warning(
            f"High Leftover Warning (≥ {thresholds.high_leftover_pct:.0f}% unsold): {flagged}. "
            "Consider reducing prepared quantities for these items."
        )
    else:
        st.success(
            f"All filtered items are below the {thresholds.high_leftover_pct:.0f}% leftover warning threshold."
        )

    left_col, right_col = st.columns(2)
    with left_col:
        fig_qty = px.bar(
            leftover_df,
            x="item",
            y="leftover",
            text="leftover",
            title="Item-Wise Leftover Quantity",
            color="leftover",
            color_continuous_scale=["#FED7AA", "#DC2626"],
            labels={"item": "Food Item", "leftover": "Leftover Units"},
        )
        fig_qty.update_traces(textposition="outside")
        fig_qty.update_coloraxes(showscale=False)
        apply_base_chart_layout(fig_qty, height=390)
        st.plotly_chart(fig_qty, use_container_width=True)

    with right_col:
        pct_plot = leftover_df.sort_values(by="leftover_percentage", ascending=False).copy()
        pct_plot["pct_label"] = pct_plot["leftover_percentage"].map(lambda val: f"{val:.1f}%")
        fig_pct = px.bar(
            pct_plot,
            x="item",
            y="leftover_percentage",
            text="pct_label",
            title="Item-Wise Leftover Percentage (%)",
            color="leftover_percentage",
            color_continuous_scale=["#FDE68A", "#EA580C", "#B91C1C"],
            labels={"item": "Food Item", "leftover_percentage": "Leftover %"},
        )
        fig_pct.add_hline(
            y=thresholds.high_leftover_pct,
            line_dash="dash",
            line_color="#DC2626",
            annotation_text=f"Warning ({thresholds.high_leftover_pct:.0f}%)",
        )
        fig_pct.update_traces(textposition="outside")
        fig_pct.update_coloraxes(showscale=False)
        apply_base_chart_layout(fig_pct, height=390)
        st.plotly_chart(fig_pct, use_container_width=True)

    table_df = leftover_df.copy()
    table_df["leftover_percentage"] = table_df["leftover_percentage"].map(lambda v: f"{v:.1f}%")
    table_df = table_df.rename(
        columns={
            "item": "Food Item",
            "quantity_available": "Available",
            "leftover": "Leftover",
            "leftover_percentage": "Leftover %",
        }
    )
    st.dataframe(table_df, width="stretch", hide_index=True)


def render_time_slot_analysis_section(df: pd.DataFrame) -> None:
    """Section D: Sales across time slots and item demand breakdown by time slot."""
    st.subheader("Time Slot Analysis")
    slot_df = get_time_slot_sales_summary(df)
    peak_slot = get_peak_sales_time_slot(df)

    total_sold = float(slot_df["quantity_sold"].sum()) if not slot_df.empty else 0.0
    peak_share = (
        (peak_slot["quantity_sold"] / total_sold) * 100.0
        if peak_slot is not None and total_sold > 0
        else 0.0
    )

    c1, c2, c3 = st.columns(3)
    with c1:
        render_kpi_card(
            "Peak Demand Time",
            peak_slot["time_slot"] if peak_slot else "—",
            f"{format_qty(peak_slot['quantity_sold'])} units sold" if peak_slot else "",
            accent="positive",
        )
    with c2:
        render_kpi_card(
            "Peak Slot Revenue",
            format_inr(peak_slot["revenue"]) if peak_slot else "—",
            f"{peak_share:.1f}% of filtered sales volume" if peak_slot else "",
            accent="positive",
        )
    with c3:
        render_kpi_card(
            "Time Slots Covered",
            str(len(slot_df)),
            "Active time windows in selection",
            accent="neutral",
        )

    slot_melted = slot_df.melt(
        id_vars="time_slot",
        value_vars=["quantity_sold", "leftover"],
        var_name="Metric",
        value_name="Units",
    )
    slot_melted["Metric"] = slot_melted["Metric"].map(
        {"quantity_sold": "Quantity Sold", "leftover": "Leftover"}
    )
    slot_order = list(slot_df["time_slot"])
    fig_slot = px.bar(
        slot_melted,
        x="time_slot",
        y="Units",
        color="Metric",
        barmode="group",
        category_orders={"time_slot": slot_order},
        title="Sales vs. Leftovers by Time Slot",
        color_discrete_map={"Quantity Sold": "#16A34A", "Leftover": "#EA580C"},
        labels={"time_slot": "Time Slot", "Units": "Units"},
    )
    apply_base_chart_layout(fig_slot, height=380)
    st.plotly_chart(fig_slot, use_container_width=True)

    item_slot_df = (
        df.groupby(["time_slot", "item"], as_index=False)["quantity_sold"]
        .sum()
    )

    col_left, col_right = st.columns(2)
    with col_left:
        fig_grouped = px.bar(
            item_slot_df,
            x="time_slot",
            y="quantity_sold",
            color="item",
            barmode="group",
            category_orders={"time_slot": slot_order},
            title="Item-Wise Sales Across Time Slots",
            labels={"time_slot": "Time Slot", "quantity_sold": "Units Sold", "item": "Food Item"},
        )
        apply_base_chart_layout(fig_grouped, height=400)
        st.plotly_chart(fig_grouped, use_container_width=True)

    with col_right:
        pivot_df = (
            item_slot_df.pivot(index="item", columns="time_slot", values="quantity_sold")
            .fillna(0)
            .reindex(columns=slot_order, fill_value=0)
        )
        fig_heat = px.imshow(
            pivot_df,
            text_auto=True,
            aspect="auto",
            color_continuous_scale="Greens",
            title="Demand Heatmap (Item × Time Slot)",
            labels=dict(x="Time Slot", y="Food Item", color="Units Sold"),
        )
        apply_base_chart_layout(fig_heat, height=400)
        st.plotly_chart(fig_heat, use_container_width=True)


def _category_accent(category: str) -> str:
    """Map recommendation category to visual accent style."""
    lower = category.lower()
    if "high leftover" in lower or "reduce" in lower:
        return "danger"
    if "review stock" in lower or "check" in lower:
        return "warning"
    if "best-selling" in lower or "high sales" in lower:
        return "positive"
    return "neutral"


def render_recommendations_section(df: pd.DataFrame) -> None:
    """Section E: Rule-based preparation recommendations and explanations."""
    st.subheader("Preparation Recommendations")

    with st.expander("Adjust Recommendation Rule Thresholds", expanded=False):
        t1, t2, t3, t4 = st.columns(4)
        with t1:
            high_sales_pct = st.slider("High Sales Threshold (%)", 50, 95, 75, step=5)
        with t2:
            low_leftover_pct = st.slider("Low Leftover Threshold (%)", 5, 35, 20, step=5)
        with t3:
            high_leftover_pct = st.slider("High Leftover Warning (%)", 20, 70, 35, step=5)
        with t4:
            sell_out_slot_pct = st.slider("Near Sell-Out Slot Leftover (%)", 0, 25, 15, step=5)

    thresholds = RecommendationThresholds(
        high_sales_pct=float(high_sales_pct),
        low_leftover_pct=float(low_leftover_pct),
        high_leftover_pct=float(high_leftover_pct),
        sell_out_slot_leftover_pct=float(sell_out_slot_pct),
    )

    report = build_recommendation_report(df, thresholds=thresholds)
    recs_df = report["recommendations"]

    st.info(report["disclaimer"])

    if recs_df.empty:
        st.warning("No recommendations can be generated for the current selection.")
        return

    categories = ["All"] + sorted(recs_df["category"].unique().tolist())
    selected_cat = st.selectbox("Filter by recommendation type", options=categories)
    visible_recs = (
        recs_df if selected_cat == "All" else recs_df[recs_df["category"] == selected_cat]
    )

    for _, row in visible_recs.iterrows():
        accent = _category_accent(str(row["category"]))
        style = ACCENT_STYLES[accent]
        safe_item = html.escape(str(row["item"]))
        safe_cat = html.escape(str(row["category"]))
        safe_obs = html.escape(str(row["observation"]))
        safe_action = html.escape(str(row["suggested_action"]))
        safe_reason = html.escape(str(row["reason"]))

        st.markdown(
            f'<div class="rec-card" style="border-left:5px solid {style["border"]};">'
            f'<div><strong style="font-size:1.05rem;color:#0F172A;">{safe_item}</strong>'
            f'<span class="rec-badge" style="background-color:{style["badge_bg"]};'
            f'color:{style["badge_text"]};">{safe_cat}</span></div>'
            f'<div class="rec-row"><strong>Observation:</strong> {safe_obs}</div>'
            f'<div class="rec-row"><strong>Suggested Action:</strong> {safe_action}</div>'
            f'<div class="rec-row"><strong>Why this is suggested:</strong> {safe_reason}</div>'
            f"</div>",
            unsafe_allow_html=True,
        )


def render_data_explorer_section(df: pd.DataFrame) -> None:
    """Section F: Searchable, sortable record table with CSV download."""
    st.subheader("Data Explorer")

    explorer_df = df.copy()
    explorer_df["date"] = explorer_df["date"].dt.strftime("%Y-%m-%d")
    explorer_df["revenue"] = explorer_df["quantity_sold"] * explorer_df["unit_price"]

    ctrl1, ctrl2, ctrl3 = st.columns([2, 1.5, 1])
    with ctrl1:
        search_query = st.text_input(
            "Search records (item, time slot, or date)",
            placeholder="Type to search, e.g. Samosa or 1-2 PM",
        ).strip()
    with ctrl2:
        sort_column = st.selectbox(
            "Sort by",
            options=list(explorer_df.columns),
            index=0,
        )
    with ctrl3:
        sort_order = st.radio(
            "Order",
            options=("Ascending", "Descending"),
            horizontal=True,
        )

    if search_query:
        q = search_query.lower()
        search_mask = (
            explorer_df["item"].str.lower().str.contains(q, na=False)
            | explorer_df["time_slot"].str.lower().str.contains(q, na=False)
            | explorer_df["date"].str.lower().str.contains(q, na=False)
        )
        explorer_df = explorer_df.loc[search_mask]

    explorer_df = explorer_df.sort_values(
        by=sort_column,
        ascending=(sort_order == "Ascending"),
    ).reset_index(drop=True)

    st.caption(f"Showing {len(explorer_df)} record(s).")

    if explorer_df.empty:
        st.info("No records match your search query.")
    else:
        display_df = explorer_df.copy()
        display_df["unit_price"] = display_df["unit_price"].map(format_inr)
        display_df["revenue"] = display_df["revenue"].map(format_inr)
        display_df = display_df.rename(
            columns={
                "date": "Date",
                "time_slot": "Time Slot",
                "item": "Food Item",
                "quantity_available": "Available",
                "quantity_sold": "Sold",
                "leftover": "Leftover",
                "unit_price": "Unit Price",
                "revenue": "Revenue",
            }
        )
        st.dataframe(display_df, width="stretch", hide_index=True)

    csv_bytes = explorer_df.to_csv(index=False).encode("utf-8")
    st.download_button(
        label="Download Filtered Data as CSV",
        data=csv_bytes,
        file_name="canteen_filtered_data.csv",
        mime="text/csv",
        type="primary",
        disabled=explorer_df.empty,
    )


def main() -> None:
    """Run the College Canteen Demand & Waste Management Streamlit application."""
    st.set_page_config(
        page_title="College Canteen Demand & Waste Management",
        layout="wide",
    )
    inject_custom_css()

    st.markdown(
        '<div class="dashboard-header">'
        '<h1 class="dashboard-title">College Canteen Demand &amp; Waste Management</h1>'
        '<p class="dashboard-subtitle">'
        "Analyze food sales, reduce leftovers, and make smarter preparation decisions."
        "</p></div>",
        unsafe_allow_html=True,
    )

    st.sidebar.title("Navigation")
    active_section = st.sidebar.radio("Go to section", options=NAV_SECTIONS)

    raw_df = load_active_dataset()
    if raw_df is None:
        return

    if st.session_state.get("using_demo_data", True):
        st.info(
            "Demonstration Data Notice: You are viewing simulated demonstration records from "
            "`data.csv`. All metrics, charts, and recommendations reflect only the currently "
            "filtered records."
        )
    else:
        uploaded_name = st.session_state.get("uploaded_filename") or "uploaded CSV"
        st.success(f"Viewing validated records from `{uploaded_name}`.")

    filtered_df = apply_sidebar_filters(raw_df)
    st.sidebar.caption(f"Showing {len(filtered_df)} of {len(raw_df)} record(s).")

    if not filtered_df.empty:
        export_df = filtered_df.copy()
        export_df["date"] = export_df["date"].dt.strftime("%Y-%m-%d")
        st.sidebar.download_button(
            label="Download Displayed Data (CSV)",
            data=export_df.to_csv(index=False).encode("utf-8"),
            file_name="canteen_displayed_data.csv",
            mime="text/csv",
            width="stretch",
        )

    if filtered_df.empty:
        st.warning(
            "No records match your selected filters. Adjust your selections or click "
            "**Reset Filters** in the sidebar."
        )
        return

    if active_section == "Overview":
        render_overview_section(filtered_df)
    elif active_section == "Sales Analytics":
        render_sales_analytics_section(filtered_df)
    elif active_section == "Leftover Analysis":
        render_leftover_analysis_section(filtered_df)
    elif active_section == "Time Slot Analysis":
        render_time_slot_analysis_section(filtered_df)
    elif active_section == "Recommendations":
        render_recommendations_section(filtered_df)
    elif active_section == "Data Explorer":
        render_data_explorer_section(filtered_df)


if __name__ == "__main__":
    main()

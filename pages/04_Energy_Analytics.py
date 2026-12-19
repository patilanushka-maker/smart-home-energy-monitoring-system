"""Energy Analytics page for the Smart Home Energy Monitoring System.

Analyzes historical software-simulated readings stored in local CSV files
(read-only). Never writes to CSV or fabricates historical records.
"""

from datetime import datetime, time, timezone
from pathlib import Path
import sys

import plotly.express as px
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.energy_analytics import (  # noqa: E402
    DEFAULT_ANALYTICS_INTERVAL_HOURS,
    build_energy_analytics_from_df,
)
from home_energy.storage import DEFAULT_CSV_PATH, load_readings  # noqa: E402


def _parse_utc_date(timestamp_str: str):
    """Convert an ISO-8601 timestamp string to a UTC date object."""
    normalized = (
        timestamp_str[:-1] + "+00:00"
        if timestamp_str.endswith("Z")
        else timestamp_str
    )
    return datetime.fromisoformat(normalized).astimezone(timezone.utc).date()


def main() -> None:
    """Render the simulated historical Energy Analytics page."""
    st.set_page_config(
        page_title="Energy Analytics | Smart Home Energy Monitoring System",
        page_icon="📈",
        layout="wide",
    )

    st.title("📈 Energy Analytics (Simulated History)")
    st.info(
        "**Simulation & Data Notice:** This page reads stored software-simulated "
        f"records from `{DEFAULT_CSV_PATH.as_posix()}` (read-only). It does not "
        "connect to physical energy meters, does not claim actual household "
        "consumption, and never writes to CSV files automatically."
    )

    try:
        raw_df = load_readings()
    except (TypeError, ValueError) as exc:
        st.error(f"Stored historical CSV data could not be validated: {exc}")
        return
    except Exception:
        st.error(
            "An unexpected error occurred while loading historical simulated records."
        )
        return

    if raw_df.empty:
        st.warning(
            f"No historical simulated records are available yet in "
            f"`{DEFAULT_CSV_PATH.as_posix()}`."
        )
        st.markdown(
            """
            ### Why is this page empty?
            - This application does **not** fabricate fake historical data or write
              CSV records automatically in the background.
            - Historical simulated records can be collected through an explicitly
              requested/manual simulation workflow in a later phase (History & Reports).
            """
        )
        return

    # E. Date and Appliance Filters
    st.subheader("Filters")
    dates = raw_df["timestamp"].map(_parse_utc_date)
    min_date = dates.min()
    max_date = dates.max()

    appliance_pairs = (
        raw_df[["appliance_id", "appliance_name"]]
        .drop_duplicates()
        .sort_values("appliance_name")
    )
    appliance_options = {"All Appliances": None}
    for _, row in appliance_pairs.iterrows():
        label = f"{row['appliance_name']} ({row['appliance_id']})"
        appliance_options[label] = row["appliance_id"]

    f1, f2, f3 = st.columns(3)
    with f1:
        start_date = st.date_input(
            "Start Date (UTC)",
            value=min_date,
            min_value=min_date,
            max_value=max_date,
        )
    with f2:
        end_date = st.date_input(
            "End Date (UTC)",
            value=max_date,
            min_value=min_date,
            max_value=max_date,
        )
    with f3:
        selected_label = st.selectbox(
            "Appliance Filter",
            options=list(appliance_options.keys()),
        )

    if start_date > end_date:
        st.error("Invalid date range: Start Date cannot be later than End Date.")
        return

    start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)
    selected_appliance_id = appliance_options[selected_label]

    try:
        analytics = build_energy_analytics_from_df(
            raw_df,
            appliance_id=selected_appliance_id,
            start_time=start_dt,
            end_time=end_dt,
            interval_hours=DEFAULT_ANALYTICS_INTERVAL_HOURS,
        )
    except (TypeError, ValueError) as exc:
        st.error(f"Unable to compute analytics for the selected filters: {exc}")
        return

    if not analytics["has_data"]:
        st.warning(
            "No historical simulated records match the selected date range and appliance filter."
        )
        return

    st.divider()

    # A. Analytics Overview
    st.subheader("Analytics Overview")
    o1, o2, o3, o4 = st.columns(4)
    o1.metric(
        "Total Simulated Energy",
        f"{analytics['total_energy_kwh']:.4f} kWh",
    )
    o2.metric(
        "Average Energy / Interval",
        f"{analytics['average_energy_per_interval_kwh']:.4f} kWh",
    )
    o3.metric(
        "Highest Recorded Power",
        f"{analytics['peak_power_w']:.2f} W",
    )
    o4.metric("Recorded Readings", analytics["record_count"])

    st.caption(
        f"**Dataset:** `{DEFAULT_CSV_PATH.as_posix()}` (`data_source={analytics['data_source']}`)  |  "
        f"**Selected Period (UTC):** `{analytics['period_start']}` to `{analytics['period_end']}`  |  "
        f"**Filter:** `{selected_label}`  |  "
        f"**Interval Assumption:** Because CSV timestamps do not guarantee continuous "
        f"real-world metering durations, each recorded power reading is evaluated over an "
        f"illustrative **{analytics['interval_hours']:g}-hour** constant-power interval."
    )

    st.divider()

    # B. Consumption Trend
    st.subheader("Consumption Trend Over Time")
    trend_df = analytics["trend_df"]
    if len(trend_df) < 2:
        st.info(
            "Only one recorded timestamp interval exists for the current selection. "
            "At least two distinct timestamps are helpful to observe a trend over time."
        )
        st.dataframe(trend_df, use_container_width=True, hide_index=True)
    else:
        trend_fig = px.line(
            trend_df,
            x="Timestamp",
            y="Estimated Energy (kWh)",
            markers=True,
            hover_data=["Household Power (W)", "Reading Count"],
            title="Estimated Simulated Household Energy Over Time (kWh)",
        )
        trend_fig.update_layout(
            xaxis_title="Timestamp (ISO-8601)",
            yaxis_title="Estimated Energy (kWh)",
            margin=dict(l=20, r=20, t=50, b=20),
        )
        st.plotly_chart(trend_fig, use_container_width=True)

    st.divider()

    # C. Appliance-wise Comparison
    st.subheader("Appliance-wise Energy Comparison")
    comp_df = analytics["appliance_comparison_df"]
    st.dataframe(comp_df, use_container_width=True, hide_index=True)

    comp_fig = px.bar(
        comp_df,
        x="Appliance Name",
        y="Total Estimated Energy (kWh)",
        hover_data=["Readings", "Average Power (W)", "Peak Power (W)"],
        title="Total Estimated Simulated Energy by Appliance (kWh)",
    )
    comp_fig.update_layout(
        xaxis_title="Appliance",
        yaxis_title="Estimated Energy (kWh)",
        margin=dict(l=20, r=20, t=50, b=20),
    )
    st.plotly_chart(comp_fig, use_container_width=True)

    st.divider()

    # D. Peak Power Analysis
    st.subheader("Peak Power Analysis")
    p1, p2 = st.columns(2)
    p1.metric("Peak Recorded Household Power", f"{analytics['peak_power_w']:.2f} W")
    p2.metric("Peak Power Timestamp", analytics["peak_timestamp"])
    st.caption(
        "**Unit Distinction:** Peak Power (W) measures the highest instantaneous "
        "simulated load recorded at a single timestamp, whereas Energy Consumption (kWh) "
        "represents cumulative simulated usage across the selected time intervals."
    )


if __name__ == "__main__":
    main()

"""History & Reports page for the Smart Home Energy Monitoring System.

Read-only historical viewer and filtered CSV report exporter for previously
saved software-simulated readings in ``data/energy_readings.csv``. Never
generates readings, modifies stored CSVs, or writes files to disk automatically.
"""

from datetime import datetime, time, timezone
from pathlib import Path
import sys

import plotly.express as px
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.cost import DEFAULT_TARIFF_INR_PER_KWH  # noqa: E402
from home_energy.energy_analytics import DEFAULT_ANALYTICS_INTERVAL_HOURS  # noqa: E402
from home_energy.history_reports import (  # noqa: E402
    REPORT_EXPORT_FILENAME,
    VALID_STATUS_FILTERS,
    build_history_report_from_df,
    export_report_to_csv_string,
)
from home_energy.settings import get_active_settings  # noqa: E402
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
    """Render the read-only History & Reports page."""
    st.set_page_config(
        page_title="History & Reports | Smart Home Energy Monitoring System",
        page_icon="🗂️",
        layout="wide",
    )

    # A. Page Introduction
    st.title("🗂️ History & Reports")
    st.caption(
        "Browse previously saved simulated household energy readings, inspect "
        "filtered trends, and download an explicit CSV report."
    )
    st.info(
        "**Simulation & Read-Only Notice:** This page displays previously saved "
        f"**software-simulated** readings from `{DEFAULT_CSV_PATH.as_posix()}`. "
        "All energy and electricity cost figures are illustrative estimates — not "
        "real sensor measurements or utility bills. Opening or filtering this page "
        "never generates, saves, or modifies historical CSV files."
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

    # G. Empty History Handling
    if raw_df.empty:
        st.warning(
            f"No historical simulated readings are available yet in "
            f"`{DEFAULT_CSV_PATH.as_posix()}`."
        )
        st.markdown(
            """
            ### About Historical Storage
            - This page displays records previously saved through the application's
              CSV storage module (`src/home_energy/storage.py`).
            - To keep historical data accurate and transparent, this page does **not**
              automatically create sample records, write to CSV, or display empty
              zero-valued charts.
            """
        )
        return

    # D. Historical Filters
    st.subheader("Filter Historical Records")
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

    f1, f2, f3, f4 = st.columns(4)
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
        selected_appliance_label = st.selectbox(
            "Appliance",
            options=list(appliance_options.keys()),
        )
    with f4:
        selected_status = st.selectbox(
            "Status",
            options=list(VALID_STATUS_FILTERS),
        )

    if start_date > end_date:
        st.error("Invalid date range: Start Date cannot be later than End Date.")
        return

    start_dt = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end_dt = datetime.combine(end_date, time.max, tzinfo=timezone.utc)

    active_settings = get_active_settings(st.session_state)

    try:
        report = build_history_report_from_df(
            raw_df,
            appliance_id=appliance_options[selected_appliance_label],
            status=selected_status,
            start_time=start_dt,
            end_time=end_dt,
            interval_hours=DEFAULT_ANALYTICS_INTERVAL_HOURS,
            rate_per_kwh=active_settings["tariff_inr_per_kwh"],
        )
    except (TypeError, ValueError) as exc:
        st.error(f"Unable to build historical report: {exc}")
        return

    if not report["has_data"]:
        st.warning(
            "No historical simulated records match the selected filters. "
            "Report export is unavailable until at least one record matches."
        )
        return

    st.divider()

    # B. Historical Overview
    st.subheader("Historical Overview")
    overview = report["overview"]
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Total Historical Records", overview["total_records"])
    m2.metric(
        "Total Estimated Energy",
        f"{overview['total_energy_kwh']:.4f} kWh",
    )
    m3.metric(
        "Average Energy / Record",
        f"{overview['average_energy_per_record_kwh']:.4f} kWh",
    )
    m4.metric(
        "Estimated Electricity Cost",
        f"₹{overview['total_estimated_cost_inr']:,.2f}",
    )
    st.caption(
        f"**Assumptions:** Because timestamps alone do not establish a real-world "
        f"metering duration, each recorded reading is evaluated over an illustrative "
        f"**{report['interval_hours']:g}-hour** interval at the illustrative default "
        f"tariff of **₹{report['rate_per_kwh']:.2f}/kWh**. These values are simulated "
        "estimates, not actual electricity bills."
    )

    st.divider()

    # C. Historical Reading Table
    st.subheader("Filtered Historical Readings")
    history_table = report["history_table"]
    st.dataframe(history_table, use_container_width=True, hide_index=True)

    # F. Report Export
    csv_payload = export_report_to_csv_string(history_table)
    st.download_button(
        label="⬇️ Download Filtered CSV Report",
        data=csv_payload,
        file_name=REPORT_EXPORT_FILENAME,
        mime="text/csv",
    )
    st.caption(
        f"Downloads only the currently filtered rows as `{REPORT_EXPORT_FILENAME}` "
        f"without modifying `{DEFAULT_CSV_PATH.as_posix()}`."
    )

    st.divider()

    # E. Historical Charts
    st.subheader("Historical Charts")
    power_trend_df = report["power_trend_df"]
    appliance_summary_df = report["appliance_summary_df"]

    st.markdown("#### 1. Historical Power Trend (W)")
    if len(power_trend_df) < 2:
        st.info(
            "Only one recorded timestamp exists in the filtered dataset. "
            "At least two distinct timestamps are needed to plot a power trend line."
        )
        st.dataframe(power_trend_df, use_container_width=True, hide_index=True)
    else:
        power_fig = px.line(
            power_trend_df,
            x="Timestamp",
            y="Household Power (W)",
            markers=True,
            hover_data=["Reading Count"],
            title="Simulated Historical Power Over Time (W)",
        )
        power_fig.update_layout(
            xaxis_title="Timestamp (ISO-8601)",
            yaxis_title="Simulated Power (W)",
            margin=dict(l=20, r=20, t=50, b=20),
        )
        st.plotly_chart(power_fig, use_container_width=True)

    c1, c2 = st.columns(2)
    with c1:
        st.markdown("#### 2. Appliance Energy Comparison (kWh)")
        energy_fig = px.bar(
            appliance_summary_df,
            x="Appliance Name",
            y="Total Estimated Energy (kWh)",
            hover_data=["Readings"],
            title="Estimated Energy Consumption by Appliance (kWh)",
        )
        energy_fig.update_layout(
            xaxis_title="Appliance",
            yaxis_title="Estimated Energy (kWh)",
            margin=dict(l=20, r=20, t=50, b=20),
        )
        st.plotly_chart(energy_fig, use_container_width=True)

    with c2:
        st.markdown("#### 3. Historical Cost Comparison (₹)")
        cost_fig = px.bar(
            appliance_summary_df,
            x="Appliance Name",
            y="Total Estimated Cost (₹)",
            hover_data=["Readings", "Total Estimated Energy (kWh)"],
            title="Estimated Electricity Cost by Appliance (₹)",
        )
        cost_fig.update_layout(
            xaxis_title="Appliance",
            yaxis_title="Estimated Cost (₹)",
            margin=dict(l=20, r=20, t=50, b=20),
        )
        st.plotly_chart(cost_fig, use_container_width=True)

    st.caption(
        "**Unit Distinction:** Power (W) reflects instantaneous simulated load at each "
        "timestamp; Energy (kWh) and Cost (₹) reflect cumulative illustrative estimates."
    )


if __name__ == "__main__":
    main()

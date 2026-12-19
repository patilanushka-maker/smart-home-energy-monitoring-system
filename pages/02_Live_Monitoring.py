"""Live Monitoring page for the Smart Home Energy Monitoring System.

Displays software-simulated instantaneous appliance power readings, rated
capacity utilization, and each appliance's share of total household load.
Refreshes only when requested by the user and never writes CSV files.
"""

from pathlib import Path
import sys

import plotly.express as px
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.live_monitoring import build_live_monitoring_data  # noqa: E402


def _load_or_refresh_live_data(force_refresh: bool = False) -> dict | None:
    """Return session-stored live monitoring readings or generate a fresh snapshot."""
    if force_refresh or "live_monitoring_data" not in st.session_state:
        try:
            st.session_state["live_monitoring_data"] = build_live_monitoring_data()
        except (TypeError, ValueError) as exc:
            st.error(f"Unable to generate simulated live readings: {exc}")
            return None
        except Exception:
            st.error(
                "An unexpected error occurred while generating simulated live readings. "
                "Please try refreshing."
            )
            return None
    return st.session_state["live_monitoring_data"]


def main() -> None:
    """Render the simulated Live Monitoring page."""
    st.set_page_config(
        page_title="Live Monitoring | Smart Home Energy Monitoring System",
        page_icon="📡",
        layout="wide",
    )

    st.title("📡 Live Monitoring (Simulated)")

    # E. Simulation Disclaimer
    st.info(
        "**Simulation Disclaimer:** All readings shown on this page are generated "
        "by software. No physical sensors or real electrical appliances are connected, "
        "and these values are illustrative estimates rather than actual electrical measurements."
    )

    header_col, action_col = st.columns([4, 1])
    with action_col:
        refresh_clicked = st.button(
            "🔄 Refresh Live Readings",
            use_container_width=True,
        )

    data = _load_or_refresh_live_data(force_refresh=refresh_clicked)
    if data is None:
        return

    with header_col:
        st.caption(
            f"**Data Source:** `{data['data_source']}`  |  "
            f"**Snapshot Timestamp (UTC):** `{data['timestamp']}`"
        )

    st.divider()

    # A. Household Power Overview
    st.subheader("Household Power Overview")
    summary = data["household_summary"]
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Current Simulated Power", f"{summary['total_current_power_w']:.2f} W")
    m2.metric("Total Rated Capacity", f"{summary['total_rated_power_w']:.2f} W")
    m3.metric("Total Appliances", summary["appliance_count"])
    m4.metric("Appliances ON", summary["appliances_on"])
    m5.metric("Appliances OFF", summary["appliances_off"])

    st.divider()

    # B. Appliance Readings Table
    st.subheader("Simulated Appliance Readings")
    table = data["appliance_table"]
    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Rated Power Used (%) shows each appliance's simulated draw relative to its "
        "illustrative rated capacity. OFF appliances always display 0%."
    )

    st.divider()

    # C. Household Load Summary
    st.subheader("Household Load Contribution")
    if summary["total_current_power_w"] <= 0.0:
        st.info(
            "Total simulated household power is currently 0.00 W (all appliances OFF). "
            "No active load contribution to display."
        )
    else:
        chart_df = table.sort_values(
            by="Current Simulated Power (W)",
            ascending=True,
        )
        fig = px.bar(
            chart_df,
            x="Current Simulated Power (W)",
            y="Appliance Name",
            orientation="h",
            text="Household Load Share (%)",
            hover_data=["Status", "Rated Power (W)", "Rated Power Used (%)"],
            title="Simulated Power Draw & Load Share by Appliance",
        )
        fig.update_traces(texttemplate="%{text:.1f}%", textposition="outside")
        fig.update_layout(
            xaxis_title="Simulated Power (W)",
            yaxis_title="Appliance",
            margin=dict(l=20, r=40, t=50, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    st.caption(
        "Refreshing updates the in-memory simulated readings only and does not write to CSV files."
    )


if __name__ == "__main__":
    main()

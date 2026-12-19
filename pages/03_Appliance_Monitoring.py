"""Appliance Monitoring page for the Smart Home Energy Monitoring System.

Provides per-appliance simulated power details, illustrative 1-hour energy
and INR cost estimates, household consumption share, and a 7-appliance
comparison table and chart. Refreshes on demand without writing CSV files.
"""

from pathlib import Path
import sys

import plotly.express as px
import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.appliance_monitoring import (  # noqa: E402
    DEFAULT_APPLIANCE_DURATION_HOURS,
    build_appliance_monitoring_data,
    get_appliance_details,
)
from home_energy.settings import get_active_settings  # noqa: E402


def _load_or_refresh_appliance_data(
    rate_per_kwh: float,
    force_refresh: bool = False,
) -> dict | None:
    """Return session-stored appliance snapshot or generate a fresh one."""
    tariff_changed = st.session_state.get("appliance_monitoring_tariff") != rate_per_kwh
    if force_refresh or tariff_changed or "appliance_monitoring_data" not in st.session_state:
        try:
            st.session_state["appliance_monitoring_data"] = (
                build_appliance_monitoring_data(rate_per_kwh=rate_per_kwh)
            )
            st.session_state["appliance_monitoring_tariff"] = rate_per_kwh
        except (TypeError, ValueError) as exc:
            st.error(f"Unable to generate simulated appliance data: {exc}")
            return None
        except Exception:
            st.error(
                "An unexpected error occurred while generating simulated appliance data. "
                "Please try refreshing."
            )
            return None
    return st.session_state["appliance_monitoring_data"]


def main() -> None:
    """Render the simulated Appliance Monitoring page."""
    st.set_page_config(
        page_title="Appliance Monitoring | Smart Home Energy Monitoring System",
        page_icon="🔌",
        layout="wide",
    )

    st.title("🔌 Appliance Monitoring (Simulated)")

    st.info(
        "**Simulation Disclaimer:** All appliance readings, energy estimates, and "
        "electricity cost figures on this page are **software-simulated**. No physical "
        "appliances or electrical sensors are connected, and this application does not "
        "control real appliances or measure actual electricity bills."
    )

    header_col, action_col = st.columns([4, 1])
    with action_col:
        refresh_clicked = st.button(
            "🔄 Refresh Simulated Snapshot",
            use_container_width=True,
        )

    active_settings = get_active_settings(st.session_state)
    data = _load_or_refresh_appliance_data(
        active_settings["tariff_inr_per_kwh"],
        force_refresh=refresh_clicked,
    )
    if data is None:
        return

    with header_col:
        st.caption(
            f"**Data Source:** `{data['data_source']}`  |  "
            f"**Snapshot Timestamp (UTC):** `{data['timestamp']}`"
        )

    st.divider()

    # A. Appliance Selection
    st.subheader("Appliance Selection")
    appliance_names = data["appliance_names"]
    if not appliance_names:
        st.error("No simulated appliances are available in the current snapshot.")
        return

    selected_name = st.selectbox(
        "Select a simulated appliance to inspect:",
        options=appliance_names,
    )

    try:
        details = get_appliance_details(data, selected_name)
    except (TypeError, ValueError) as exc:
        st.error(f"Invalid appliance selection: {exc}")
        return

    st.markdown(
        f"**Selected Appliance:** {details['appliance_name']}  |  "
        f"**Current Simulated Status:** `{details['status']}`"
    )

    st.divider()

    # B. Individual Appliance Details
    st.subheader(f"Individual Appliance Details — {details['appliance_name']}")
    d1, d2, d3, d4, d5 = st.columns(5)
    d1.metric("Current Simulated Power", f"{details['power_w']:.2f} W")
    d2.metric("Rated Power", f"{details['rated_power_w']:.2f} W")
    d3.metric("Rated Power Usage", f"{details['rated_usage_pct']:.2f}%")
    d4.metric(
        f"Estimated Energy ({DEFAULT_APPLIANCE_DURATION_HOURS:g}-Hour)",
        f"{details['energy_kwh']:.4f} kWh",
    )
    d5.metric(
        "Estimated Electricity Cost",
        f"₹{details['estimated_cost_inr']:,.2f}",
    )
    st.caption(
        f"Note: Energy assumes constant instantaneous simulated power over an illustrative "
        f"**{details['duration_hours']:g}-hour** interval (not actual daily consumption). "
        f"Cost uses the illustrative flat default tariff of **₹{details['rate_per_kwh']:.2f}/kWh** "
        "and is not an actual electricity bill."
    )

    st.divider()

    # D. Consumption Share
    st.subheader("Household Consumption Share")
    total_power_w = data["household_summary"]["total_current_power_w"]
    s1, s2 = st.columns(2)
    s1.metric(
        "Contribution to Household Load",
        f"{details['household_load_share_pct']:.2f}%",
    )
    s2.metric(
        "Total Simulated Household Power",
        f"{total_power_w:.2f} W",
    )
    if total_power_w <= 0.0:
        st.caption(
            "Total simulated household power is currently 0.00 W (all appliances OFF), "
            "so load contribution is 0.00%."
        )

    st.divider()

    # C. Appliance Comparison
    st.subheader("Appliance Comparison (All 7 Simulated Appliances)")
    comparison_table = data["comparison_table"]
    st.dataframe(
        comparison_table,
        use_container_width=True,
        hide_index=True,
    )

    chart_df = comparison_table.sort_values(
        by="Current Simulated Power (W)",
        ascending=False,
    )
    fig = px.bar(
        chart_df,
        x="Appliance Name",
        y="Current Simulated Power (W)",
        color="Status",
        hover_data=["Rated Power (W)", "Estimated 1-Hour Energy (kWh)"],
        title="Current Simulated Power Comparison Across Appliances",
    )
    fig.update_layout(
        xaxis_title="Appliance",
        yaxis_title="Simulated Power (W)",
        margin=dict(l=20, r=20, t=50, b=20),
    )
    st.plotly_chart(fig, use_container_width=True)

    st.caption(
        "Refreshing updates the in-memory simulated snapshot only and does not write to CSV files."
    )


if __name__ == "__main__":
    main()

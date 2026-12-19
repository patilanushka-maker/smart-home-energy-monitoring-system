"""Dashboard page for the Smart Home Energy Monitoring System.

Displays a software-simulated household overview, illustrative 1-hour energy
and cost estimates, simulated alert counts, and an appliance summary table.
Refreshing generates a new in-memory snapshot without writing to CSV files.
"""

from pathlib import Path
import sys

import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy.dashboard import (  # noqa: E402
    DEFAULT_DASHBOARD_DURATION_HOURS,
    build_dashboard_data,
)
from home_energy.settings import get_active_settings  # noqa: E402


def _load_or_refresh_dashboard_data(
    settings: dict[str, float],
    force_refresh: bool = False,
) -> dict | None:
    """Return the current session dashboard snapshot or generate a fresh one."""
    settings_changed = st.session_state.get("dashboard_settings") != settings
    if force_refresh or settings_changed or "dashboard_data" not in st.session_state:
        try:
            st.session_state["dashboard_data"] = build_dashboard_data(
                rate_per_kwh=settings["tariff_inr_per_kwh"],
                household_threshold_w=settings["household_high_power_w"],
                appliance_threshold_w=settings["appliance_high_power_w"],
                spike_percent=settings["power_spike_percent"],
            )
            st.session_state["dashboard_settings"] = dict(settings)
        except (TypeError, ValueError) as exc:
            st.error(f"Unable to generate simulated dashboard data: {exc}")
            return None
        except Exception:
            st.error(
                "An unexpected error occurred while preparing simulated dashboard data. "
                "Please try refreshing the snapshot."
            )
            return None
    return st.session_state["dashboard_data"]


def main() -> None:
    """Render the simulated household Dashboard page."""
    st.set_page_config(
        page_title="Dashboard | Smart Home Energy Monitoring System",
        page_icon="📊",
        layout="wide",
    )

    st.title("📊 Household Energy Dashboard")
    st.caption(
        "All values below are software-simulated estimates. No physical sensors "
        "or real electricity meters are connected."
    )

    header_col, action_col = st.columns([4, 1])
    with action_col:
        refresh_clicked = st.button(
            "🔄 Refresh Simulated Readings",
            use_container_width=True,
        )

    active_settings = get_active_settings(st.session_state)
    data = _load_or_refresh_dashboard_data(
        active_settings,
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

    # A. Simulated Household Overview
    st.subheader("Simulated Household Overview")
    household = data["household_summary"]
    h1, h2, h3, h4, h5 = st.columns(5)
    h1.metric(
        "Current Simulated Power",
        f"{household['total_current_power_w']:.2f} W",
    )
    h2.metric(
        "Total Rated Capacity",
        f"{household['total_rated_power_w']:.2f} W",
    )
    h3.metric("Total Appliances", household["appliance_count"])
    h4.metric("Appliances ON", household["appliances_on"])
    h5.metric("Appliances OFF", household["appliances_off"])

    st.divider()

    # B. Illustrative 1-Hour Energy & Estimated Cost Summary
    st.subheader("Estimated Energy & Cost Summary (Illustrative 1-Hour Interval)")
    energy = data["energy_summary"]
    cost = data["cost_summary"]

    e1, e2 = st.columns(2)
    e1.metric(
        f"Estimated Energy ({DEFAULT_DASHBOARD_DURATION_HOURS:g}-Hour Interval)",
        f"{energy['total_energy_kwh']:.4f} kWh",
    )
    e2.metric(
        "Estimated Electricity Cost",
        f"₹{cost['total_estimated_cost_inr']:,.2f}",
    )
    st.caption(
        f"Note: Energy is calculated over an illustrative **{energy['duration_hours']:g}-hour** "
        "interval assuming constant instantaneous simulated power — this is **not** actual "
        f"daily consumption. Cost uses an illustrative flat tariff of "
        f"**₹{cost['rate_per_kwh']:.2f}/kWh** and does not represent an actual utility bill."
    )

    st.divider()

    # C. Simulated Alert Summary
    st.subheader("Simulated Alert Summary")
    alert_summary = data["alert_summary"]
    a1, a2, a3 = st.columns(3)
    a1.metric("Total Simulated Alerts", alert_summary["total_alerts"])
    a2.metric("WARNING Alerts", alert_summary["warning_count"])
    a3.metric("INFO Alerts", alert_summary["info_count"])
    st.caption(
        "Alerts are generated from simulated readings against illustrative software "
        "thresholds and do **not** represent real electrical faults or safety warnings."
    )

    if alert_summary["alerts"]:
        for alert in alert_summary["alerts"]:
            if alert["severity"] == "WARNING":
                st.warning(f"[{alert['alert_type']}] {alert['message']}")
            else:
                st.info(f"[{alert['alert_type']}] {alert['message']}")
    else:
        st.success("No simulated threshold alerts triggered for this snapshot.")

    st.divider()

    # D. Appliance Overview
    st.subheader("Appliance Overview (Simulated)")
    st.dataframe(
        data["appliance_table"],
        use_container_width=True,
        hide_index=True,
    )
    st.caption(
        "Refreshing updates the in-memory simulated snapshot only and does not write to CSV files."
    )


if __name__ == "__main__":
    main()

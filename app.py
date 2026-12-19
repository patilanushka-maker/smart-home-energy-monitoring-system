"""Streamlit entry point for the Smart Home Energy Monitoring System.

Software-based IoT simulation only. No physical sensors, real electricity
meters, or appliance control hardware are connected.
"""

from pathlib import Path
import sys

import streamlit as st

SRC_DIR = Path(__file__).resolve().parent / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))


def main() -> None:
    """Render the home entry page with simulation notice and navigation guide."""
    st.set_page_config(
        page_title="Smart Home Energy Monitoring System",
        page_icon="⚡",
        layout="wide",
    )

    st.title("⚡ Smart Home Energy Monitoring System")
    st.caption("Software-based IoT household electricity simulation (Portfolio Project)")

    st.info(
        "**Simulation Notice:** All sensor readings, energy figures, electricity "
        "cost estimates, and alerts in this application are **software-simulated**. "
        "No physical sensors, electrical meters, or appliance control hardware are "
        "connected, and outputs do not represent real electricity measurements or utility bills."
    )

    st.markdown(
        """
        ### Welcome

        This application simulates electricity usage across common household appliances
        to help visualize power load, estimated energy consumption, illustrative
        electricity costs, and threshold-based alerts.

        ### How to Navigate

        Use the **Streamlit sidebar on the left** to explore all nine implemented pages:
        - **01 Dashboard** — Simulated household overview, 1-hour energy & cost estimates, alerts, and appliance table.
        - **02 Live Monitoring** — On-demand simulated appliance readings, rated usage %, and load share chart.
        - **03 Appliance Monitoring** — Per-appliance inspection, 1-hour energy & cost, and 7-appliance comparison.
        - **04 Energy Analytics** — Read-only historical CSV trends, appliance comparison, and peak power (W) analysis.
        - **05 Electricity Cost** — Household & appliance INR cost breakdown, formula, and read-only historical estimates.
        - **06 Alerts & Notifications** — Simulated high-power and consecutive-snapshot power-spike alerts with filters.
        - **07 History & Reports** — Read-only historical CSV viewer, Power/Energy/Cost charts, and CSV report export.
        - **08 Settings** — Session-based configuration for illustrative tariff (`₹8.00/kWh` default) and alert thresholds.
        - **09 About Project** — Architecture overview, verified technology stack, assumptions, limitations, and disclaimer.
        """
    )

    st.divider()
    st.caption(
        "Tip: Select **01 Dashboard** from the left sidebar to inspect a simulated "
        "household snapshot and refresh readings on demand."
    )


if __name__ == "__main__":
    main()

"""About Project page for the Smart Home Energy Monitoring System.

Provides an educational and architectural overview of the software-simulated
application, its nine implemented pages, verified technology stack, modeling
assumptions, intentional limitations, learning outcomes, and safety disclaimer.
"""

from pathlib import Path
import sys

import streamlit as st

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from home_energy import __version__  # noqa: E402
from home_energy.alerts import (  # noqa: E402
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
)
from home_energy.cost import DEFAULT_TARIFF_INR_PER_KWH  # noqa: E402


def main() -> None:
    """Render the About Project documentation page."""
    st.set_page_config(
        page_title="About Project | Smart Home Energy Monitoring System",
        page_icon="ℹ️",
        layout="wide",
    )

    st.title("About Project")
    st.caption(
        f"Smart Home Energy Monitoring System — Version {__version__} "
        "(Software-Based IoT Simulation)"
    )

    # A. Project Introduction
    st.subheader("Project Introduction")
    st.markdown(
        """
        **Smart Home Energy Monitoring System** is a Python-based software simulation
        created for educational and portfolio purposes. It demonstrates how a modular
        smart home energy monitoring application can generate, validate, analyze, and
        present simulated household electricity usage across a multipage web interface.

        **Key Simulation Facts:**
        - No physical sensors or smart meters are connected.
        - No actual electrical measurements are collected.
        - No physical appliances are controlled or switched.
        - All appliance readings, energy figures, cost estimates, and alerts are simulated.
        """
    )

    st.divider()

    # B. Project Objectives
    st.subheader("Project Objectives")
    st.markdown(
        """
        1. Simulate household appliance power readings across common home devices.
        2. Present clear household energy consumption summaries and visual comparisons.
        3. Estimate electricity consumption (kWh) and estimated electricity cost (₹).
        4. Demonstrate configurable threshold-based alert evaluation.
        5. Analyze and export previously saved simulated readings from local CSV storage.
        6. Provide validated, session-based application configuration settings.
        7. Demonstrate a clean, modular, well-tested Python and Streamlit architecture.
        """
    )

    st.divider()

    # C. Application Features (All 9 Implemented Pages)
    st.subheader("Application Features (9 Implemented Pages)")
    col_left, col_right = st.columns(2)

    with col_left:
        st.markdown(
            """
            1. **Dashboard (`01_Dashboard.py`)**
               Displays a simulated household power overview, illustrative 1-hour
               energy and INR cost estimates, simulated alert counts, and an
               appliance summary table with on-demand refresh.
            2. **Live Monitoring (`02_Live_Monitoring.py`)**
               Displays on-demand software-simulated instantaneous appliance
               readings, rated power utilization percentages, and each appliance's
               contribution to total household load. *(Uses manual refresh only,
               not real-time hardware streaming.)*
            3. **Appliance Monitoring (`03_Appliance_Monitoring.py`)**
               Allows selecting any of the seven simulated appliances to inspect
               power draw, rated capacity usage, illustrative 1-hour energy and
               cost estimates, household load share, and a 7-appliance comparison.
            4. **Energy Analytics (`04_Energy_Analytics.py`)**
               Read-only historical analytics over `data/energy_readings.csv` with
               UTC date and appliance filters, consumption trend line chart,
               appliance comparison, and peak power (W) analysis.
            5. **Electricity Cost (`05_Electricity_Cost.py`)**
               Breaks down estimated household and per-appliance electricity
               expenses in INR, highlights highest and lowest cost appliances,
               explains the cost formula, and provides read-only historical cost
               estimates when CSV history exists.
            """
        )

    with col_right:
        st.markdown(
            """
            6. **Alerts & Notifications (`06_Alerts_and_Notifications.py`)**
               Evaluates simulated household high-power, individual appliance
               high-power, and consecutive-snapshot power-spike alerts with
               severity, alert-type, and appliance filters.
            7. **History & Reports (`07_History_and_Reports.py`)**
               Read-only historical viewer over `data/energy_readings.csv` with
               date, appliance, and status filters, Power (W) / Energy (kWh) /
               Cost (₹) charts, and explicit filtered CSV report download.
            8. **Settings (`08_Settings.py`)**
               Provides validated, session-based controls (`st.session_state`) for
               the illustrative electricity tariff and simulated alert thresholds,
               including active summary cards and Reset to Defaults.
            9. **About Project (`09_About_Project.py`)**
               Documents the project's purpose, architecture, verified technology
               stack, calculation assumptions, intentional scope boundaries,
               learning outcomes, and safety disclaimer.
            """
        )

    st.divider()

    # D. Technology Stack & E. Project Architecture
    tech_col, arch_col = st.columns(2)

    with tech_col:
        st.subheader("Technology Stack")
        st.markdown(
            """
            Verified against `requirements.txt` and the project codebase:
            - **Python** — Core language, simulation logic, validation, and utilities.
            - **Streamlit** (`streamlit>=1.35.0`) — Multipage web interface and session state.
            - **Pandas** (`pandas>=2.2.0`) — Tabular data processing, filtering, and aggregation.
            - **Plotly** (`plotly>=5.22.0`) — Interactive bar and time-series charts.
            - **CSV** (Python standard library) — Lightweight local storage and report export.
            - **Pytest** (`pytest>=8.2.0`) — Automated unit and integration testing.
            """
        )

    with arch_col:
        st.subheader("Project Architecture")
        st.markdown(
            """
            The codebase separates presentation from business logic for readability
            and testability:
            - **Streamlit Presentation Layer (`app.py`, `pages/`)** — Nine focused
              pages handling user interaction, layout, and visualization.
            - **Core Business Logic (`src/home_energy/`)** — Reusable pure-Python
              functions for energy (`energy.py`), cost (`cost.py`), alerts
              (`alerts.py`), settings (`settings.py`), and page helpers.
            - **Simulation & Validation (`simulator.py`, `validation.py`)** — Generates
              standardized simulated readings and enforces strict schema and bounds checks.
            - **CSV Historical Storage (`storage.py`, `data/`)** — Append-only validated
              CSV persistence and read-only historical loading and filtering.
            - **Automated Tests (`tests/`)** — Comprehensive Pytest suites covering core
              modules, validation edge cases, storage safety, and page helpers.
            """
        )

    st.divider()

    # F. Simulation and Calculation Assumptions & G. Project Limitations
    assump_col, limit_col = st.columns(2)

    with assump_col:
        st.subheader("Simulation and Calculation Assumptions")
        st.markdown(
            f"""
            1. Appliance power ratings (7 household profiles) are illustrative defaults,
               not measured manufacturer specifications.
            2. `ON` appliance power readings are software-simulated within each
               appliance's configured rated power range.
            3. `OFF` appliances always report `0.0 W` (no standby or vampire power).
            4. Energy is calculated as `Energy (kWh) = Power (W) × Duration (hours) ÷ 1000`.
            5. Historical CSV analytics and reports apply a documented illustrative
               **1-hour** constant-power assumption per recorded reading.
            6. The default illustrative flat electricity tariff is
               **₹{DEFAULT_TARIFF_INR_PER_KWH:.2f}/kWh** (excluding slabs, taxes, and fixed charges).
            7. Configurable settings apply within the active browser session only.
            8. Default alert thresholds (**{DEFAULT_HOUSEHOLD_HIGH_POWER_W:.0f} W** household,
               **{DEFAULT_APPLIANCE_HIGH_POWER_W:.0f} W** appliance,
               **{DEFAULT_POWER_SPIKE_PERCENT:.0f}%** spike) are illustrative software
               thresholds, not electrical safety limits.
            """
        )

    with limit_col:
        st.subheader("Intentional Scope Boundaries")
        st.markdown(
            """
            To keep the project beginner-friendly and focused on software simulation
            and clean application architecture, the following are intentionally
            out of scope:
            - No physical hardware or microcontrollers (such as ESP32).
            - No real electrical sensor measurements.
            - No MQTT messaging brokers.
            - No external cloud services or remote databases.
            - No actual appliance control or automated switching.
            - No external email, SMS, or push notification delivery.
            - No permanent file/database persistence for session settings.
            - Historical analytics and reports require previously saved CSV records
              in `data/energy_readings.csv` (pages do not fabricate history).
            """
        )

    st.divider()

    # H. Learning Outcomes
    st.subheader("Learning Outcomes Demonstrated")
    l1, l2 = st.columns(2)
    with l1:
        st.markdown(
            """
            - Python programming with clear function design and type hints.
            - Modular application architecture separating UI and domain logic.
            - Explicit schema and numeric input validation.
            - Tabular data processing and aggregation with Pandas.
            - Interactive data visualization with Plotly.
            """
        )
    with l2:
        st.markdown(
            """
            - Streamlit multipage application development.
            - Safe CSV file handling, filtering, and in-memory report export.
            - Automated unit and integration testing with Pytest.
            - Session-state configuration management.
            - Fundamental energy (kWh) and flat-tariff electricity cost calculations.
            """
        )

    st.divider()

    # I. Project Disclaimer
    st.subheader("Project Disclaimer")
    st.warning(
        "This application is an educational software simulation. All appliance "
        "readings, energy estimates, costs, and alerts are illustrative. It is "
        "not connected to real electrical equipment and must not be used for "
        "electrical safety decisions or actual electricity billing."
    )


if __name__ == "__main__":
    main()

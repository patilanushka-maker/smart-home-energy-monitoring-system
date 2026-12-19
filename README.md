# Smart Home Energy Monitoring System

A modular, software-based IoT simulation built with Python and Streamlit for monitoring household electricity usage, analyzing appliance-level power demand, estimating electricity costs, evaluating threshold-based alerts, and exporting historical CSV reports.

> **Important Simulation Notice**
> - **Software Simulation Only:** All appliance readings, energy calculations, cost estimates, and alerts in this application are generated in software. No physical sensors, smart meters, ESP32 microcontrollers, MQTT brokers, or cloud services are connected.
> - **No Physical Control:** This application does not control or switch real household appliances.
> - **Illustrative Estimates Only:** Electricity cost figures use a configurable flat illustrative tariff and do not represent actual utility bills, slab billing, taxes, fixed charges, or certified electrical measurements.

---

## Executive Summary

Understanding where household electricity goes is difficult without structured visibility into appliance-level demand, cost drivers, and load spikes. The **Smart Home Energy Monitoring System** demonstrates how a clean, maintainable web application can organize and present smart home energy telemetry without requiring physical hardware.

Designed for both technical reviewers and non-technical stakeholders, the project separates reusable Python domain logic (`src/home_energy/`) from a nine-page Streamlit web interface (`pages/`), backed by strict schema validation, read-only historical analytics, session-based configuration, and an automated Pytest suite of 243 tests.

---

## Key Features (9 Implemented Pages)

Accessible via the Streamlit sidebar navigation:

1. **Dashboard (`pages/01_Dashboard.py`):** Displays a high-level simulated household overview (current load in W, rated capacity in W, appliances ON/OFF), illustrative 1-hour energy (kWh) and INR cost estimates, simulated alert counts, an appliance summary table, and on-demand snapshot refresh.
2. **Live Monitoring (`pages/02_Live_Monitoring.py`):** Displays on-demand software-simulated instantaneous power readings across all seven household appliances, rated capacity utilization percentages, and a horizontal bar chart showing each appliance's share of total household load.
3. **Appliance Monitoring (`pages/03_Appliance_Monitoring.py`):** Provides an appliance selector dropdown to inspect individual simulated power draw, rated power usage percentage, illustrative 1-hour energy and INR cost estimates, household load contribution, and a 7-appliance comparison table and chart.
4. **Energy Analytics (`pages/04_Energy_Analytics.py`):** Read-only historical analytics over `data/energy_readings.csv` with UTC date and appliance filters, chronological consumption trend chart, appliance-wise comparison table and bar chart, and peak power (W) analysis.
5. **Electricity Cost (`pages/05_Electricity_Cost.py`):** Breaks down estimated household and per-appliance electricity expenses in INR, highlights highest-cost and lowest-cost appliances, explains the cost formula, and provides read-only historical cost estimates when CSV history exists.
6. **Alerts & Notifications (`pages/06_Alerts_and_Notifications.py`):** Evaluates three simulated alert rules (household high power, individual appliance high power, and consecutive-snapshot power spikes) with severity, alert-type, and appliance filters.
7. **History & Reports (`pages/07_History_and_Reports.py`):** Read-only historical CSV viewer with UTC date, appliance, and status filters, Power (W), Energy (kWh), and Cost (INR) charts, and explicit in-memory filtered CSV report download (`smart_home_energy_history_report.csv`).
8. **Settings (`pages/08_Settings.py`):** Validated, session-based configuration (`st.session_state`) for the illustrative electricity tariff and simulated alert thresholds, with active summary cards, explicit Save Settings, and Reset to Defaults.
9. **About Project (`pages/09_About_Project.py`):** Summarizes the project purpose, architecture, verified technology stack, calculation assumptions, intentional scope boundaries, learning outcomes, and safety disclaimer.

---

## Application Screenshots

### 1. Live Monitoring (Simulated)
![Live Monitoring](Images/02_live_monitoring.png)

### 2. Appliance Monitoring
![Appliance Monitoring](Images/03_appliance_monitoring.png)

### 3. Electricity Cost Estimator
![Electricity Cost Estimator](Images/05_electricity_cost.png)

### 4. Alerts & Notifications
![Alerts and Notifications](Images/06_alerts_and_notifications.png)

### 5. Session-Based Settings
![Settings](Images/08_settings.png)

---

## Architecture Overview

The application uses a strict two-layer separation so all business logic can be tested independently of the web UI:

- **Presentation Layer (`app.py`, `pages/`):** Nine focused Streamlit pages handling user inputs, layout, session state, and Plotly visualizations. No core calculation formulas are duplicated in UI files.
- **Core Business Logic (`src/home_energy/`):**
  - `simulator.py`: Generates timezone-aware simulated readings for 7 illustrative household appliances (`Fan`, `Television`, `Refrigerator`, `Air Conditioner`, `Washing Machine`, `Lights`, `Laptop`) with optional random seeds for reproducibility.
  - `validation.py`: Enforces strict schema, type, finite-number, non-boolean, ON/OFF consistency, and `data_source="simulated"` checks without silently repairing invalid records.
  - `energy.py`: Calculates simulated energy consumption (`Energy (kWh) = Power (W) * Duration (hours) / 1000`).
  - `cost.py`: Calculates estimated flat-tariff electricity costs in INR (`Estimated Cost (INR) = Energy (kWh) * Tariff (INR/kWh)`).
  - `alerts.py`: Evaluates household high-power, appliance high-power, and consecutive-snapshot percentage power-spike rules.
  - `storage.py`: Provides validated append-only CSV writes (never triggered automatically) and read-only historical loading and filtering.
  - `settings.py`: Manages validated session-only configuration overrides and reset-to-defaults.
  - Page view-model helpers (`dashboard.py`, `live_monitoring.py`, `appliance_monitoring.py`, `energy_analytics.py`, `electricity_cost.py`, `alert_monitoring.py`, `history_reports.py`): Assemble validated data for each Streamlit page.

---

## Technology Stack

Verified against `requirements.txt` and the project codebase:

| Component | Technology | Purpose |
| :--- | :--- | :--- |
| Language | Python 3.10+ | Core simulation, validation, calculations, and utilities |
| Web UI | Streamlit (`>=1.35.0`) | Multipage web interface and session state management |
| Data Processing | Pandas (`>=2.2.0`) | Tabular data manipulation, grouping, and filtering |
| Visualization | Plotly (`>=5.22.0`) | Interactive bar and time-series charts |
| Persistence | CSV (Python standard library) | Lightweight local storage and in-memory report export |
| Testing | Pytest (`>=8.2.0`) | Automated unit and integration test suite (243 tests) |

---

## Project Structure

```text
Smart Home Energy Monitoring System/
├── app.py                              # Streamlit application entry point
├── pages/                              # Multipage Streamlit views (9 pages)
│   ├── 01_Dashboard.py
│   ├── 02_Live_Monitoring.py
│   ├── 03_Appliance_Monitoring.py
│   ├── 04_Energy_Analytics.py
│   ├── 05_Electricity_Cost.py
│   ├── 06_Alerts_and_Notifications.py
│   ├── 07_History_and_Reports.py
│   ├── 08_Settings.py
│   └── 09_About_Project.py
├── src/
│   └── home_energy/                    # Core logic & page helpers (no UI code)
│       ├── __init__.py
│       ├── simulator.py                # Simulated household appliance readings
│       ├── validation.py               # Strict schema & value validation
│       ├── energy.py                   # Energy calculations (kWh)
│       ├── cost.py                     # Estimated INR cost calculations
│       ├── alerts.py                   # Threshold & power-spike alerts
│       ├── storage.py                  # Validated CSV append, load & filter
│       ├── settings.py                 # Session-based configuration & validation
│       ├── dashboard.py                # Dashboard view-model helper
│       ├── live_monitoring.py          # Live Monitoring view-model helper
│       ├── appliance_monitoring.py     # Appliance Monitoring view-model helper
│       ├── energy_analytics.py         # Historical Energy Analytics helper
│       ├── electricity_cost.py         # Electricity Cost view-model helper
│       ├── alert_monitoring.py         # Alerts & Notifications view-model helper
│       └── history_reports.py          # Read-only History & Reports helper
├── tests/                              # Automated Pytest suite (14 test modules)
├── Images/                             # UI screenshots linked in README
├── data/                               # Local CSV storage folder (gitignored CSVs)
├── docs/                               # Architecture, data flow & validation docs
├── requirements.txt
├── .gitignore
├── LICENSE
└── README.md
```

---

## Installation & Running Locally

Verified on Python 3.10+.

### Windows (PowerShell)

1. **Clone the repository:**
   ```powershell
   git clone https://github.com/patilanushka-maker/smart-home-energy-monitoring-system.git
   cd "Smart Home Energy Monitoring System"
   ```
2. **Create a virtual environment:**
   ```powershell
   python -m venv .venv
   ```
3. **Activate the virtual environment:**
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```
4. **Install dependencies:**
   ```powershell
   pip install -r requirements.txt
   ```
5. **Start the Streamlit application:**
   ```powershell
   streamlit run app.py
   ```
6. Open `http://localhost:8501` in your browser and use the left sidebar to explore all nine pages.

### macOS / Linux (Bash)

```bash
git clone <your-repository-url>
cd "Smart Home Energy Monitoring System"
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py
```

---

## Running Automated Tests

Run the full Pytest suite from the project root with `src` on `PYTHONPATH`:

**Windows (PowerShell):**
```powershell
$env:PYTHONPATH = "src"
python -m pytest -v
```

**macOS / Linux (Bash):**
```bash
PYTHONPATH=src python -m pytest -v
```

---

## Simulation Assumptions & Intentional Limitations

- **Illustrative Appliance Profiles:** Rated wattages for the 7 default appliances are illustrative defaults, not measured manufacturer specifications. OFF appliances always draw `0.0 W`.
- **Illustrative 1-Hour Interval:** Snapshot and historical energy figures evaluate instantaneous simulated power over an explicit illustrative 1-hour constant-power interval. They do not represent continuous real-world metering or actual daily consumption.
- **Illustrative Flat Tariff:** Cost estimates default to `8.00 INR/kWh` (`DEFAULT_TARIFF_INR_PER_KWH`) and exclude utility slabs, taxes, fixed charges, and time-of-day tariffs.
- **Illustrative Alert Thresholds:** Default thresholds (`2000 W` household, `1200 W` individual appliance, `50%` power spike) are software defaults, not electrical safety limits.
- **Session-Based Settings Only:** Configuration changes in `08 Settings` persist within the active browser session (`st.session_state`) and reset on application restart. No configuration files or databases are written.
- **Read-Only Historical Views:** `04 Energy Analytics`, `05 Electricity Cost`, and `07 History & Reports` read `data/energy_readings.csv` without fabricating history or writing CSV files automatically.
- **No External Hardware or Integrations:** No physical sensors, microcontrollers, MQTT brokers, cloud platforms, authentication, or external notification channels (email/SMS/push) are included.

---

## Technical Documentation

Detailed technical documentation is maintained in the [`docs/`](docs/README.md) directory:

- [System Architecture](docs/01-architecture.md)
- [Data Flow](docs/02-data-flow.md)
- [Simulated Data Schema](docs/03-dataset.md)
- [Modules & Internal Workings](docs/04-modules.md)
- [Pages & Navigation](docs/05-pages-and-navigation.md)
- [Execution & Validation Log](docs/06-execution-and-validation-log.md)

---

## License

This project is licensed under the MIT License. See [LICENSE](LICENSE) for details.

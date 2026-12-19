# Data Flow

> *Status: Implemented across Phases 2–16.*

## 1. End-to-End Implemented Pipeline

1. **Simulation (`simulator.py`):** Generates synthetic timestamped power readings (Watts) for 7 illustrative household appliances (`OFF` → `0.0 W`; `ON` → bounded random variation between `35%` and `100%` of rated power) with `data_source="simulated"` and UTC timezone-aware timestamps.
2. **Validation & Processing (`validation.py`):** Validates required fields, non-empty identifiers, timezone-aware ISO-8601 timestamps, finite numeric bounds (rejecting booleans, `NaN`, and `±inf`), `ON`/`OFF` consistency, and `data_source="simulated"`, and converts valid lists into typed Pandas DataFrames.
3. **Energy Calculations (`energy.py`):** Computes simulated energy in `kWh` using `Power (W) × Duration (hours) ÷ 1000` (default illustrative 1-hour interval for snapshots and per-recorded historical intervals).
4. **Cost Estimation (`cost.py`):** Applies the active session flat tariff (default `₹8.00/kWh`, illustrative only) to calculate estimated INR costs.
5. **Alert Generation (`alerts.py`):** Evaluates simulated readings against active session thresholds (defaults: `2000 W` household, `1200 W` individual appliance, `50%` consecutive-snapshot power spike).
6. **Session Configuration (`settings.py`):** Stores validated tariff and threshold overrides in `st.session_state["app_settings"]` for the current session only (no file persistence).
7. **CSV Storage (`storage.py`):** Appends validated readings to `data/energy_readings.csv` only when explicitly called, and provides read-only loading and filtering for `04 Energy Analytics`, `05 Electricity Cost`, and `07 History & Reports` (plus in-memory filtered CSV report downloads).
8. **Page Helpers & UI (`src/home_energy/*` → `pages/*.py`):** Reusable helper modules assemble view data for Streamlit pages without duplicating business logic or writing CSV files automatically.

## 2. Implemented Data Flow Diagram

```mermaid
flowchart LR
    SET["settings.py\n(Session Tariff & Thresholds)"] --> HLP["Page Helpers\n(dashboard, live, appliance,\nanalytics, cost, alerts, history)"]
    SIM["simulator.py\n(Simulated Readings)"] --> VAL["validation.py\n(Validate & Normalize)"]
    VAL --> ENG["energy.py\n(kWh Calculations)"]
    VAL --> ALR["alerts.py\n(Threshold & Spike Checks)"]
    VAL --> STO["storage.py\n(Explicit Save / Read-Only Load)"]
    ENG --> COST["cost.py\n(Estimated INR Cost)"]
    ENG --> HLP
    COST --> HLP
    ALR --> HLP
    STO <--> DATA[("data/energy_readings.csv\n(Read-Only from UI)")]
    STO --> HLP
    HLP --> UI["Streamlit Pages\n(app.py & pages/01-09)"]
```

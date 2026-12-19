# System Architecture

## 1. High-Level Overview

The **Smart Home Energy Monitoring System** is a beginner-friendly, modular Python application built with Streamlit. It uses a clean two-layer separation:

1. **Core Logic Layer (`src/home_energy/`)** — Pure Python functions responsible for simulating readings, validating data, computing energy usage and estimated costs, generating threshold alerts, and reading/writing CSV files. No Streamlit UI code lives here.
2. **Presentation Layer (`app.py` and `pages/`)** — Multipage Streamlit UI where each page has a single, clear responsibility and imports shared functions from `src/home_energy/` rather than duplicating business logic.

## 2. Architecture Diagram

```mermaid
flowchart TD
    subgraph UI["Presentation Layer (Streamlit)"]
        APP["app.py (Entry Point & Navigation)"]
        P1["01_Dashboard.py"]
        P2["02_Live_Monitoring.py"]
        P3["03_Appliance_Monitoring.py"]
        P4["04_Energy_Analytics.py"]
        P5["05_Electricity_Cost.py"]
        P6["06_Alerts_and_Notifications.py"]
        P7["07_History_and_Reports.py"]
        P8["08_Settings.py"]
        P9["09_About_Project.py"]
    end

    subgraph CORE["Core Package (src/home_energy/)"]
        SIM["simulator.py"]
        VAL["validation.py"]
        ENG["energy.py"]
        COST["cost.py"]
        ALR["alerts.py"]
        STO["storage.py"]
        SET["settings.py"]
        HLP["Page Helpers (dashboard, live_monitoring, appliance_monitoring,\nenergy_analytics, electricity_cost, alert_monitoring, history_reports)"]
    end

    DATA[("data/ (Local CSV Files)")]
    TESTS["tests/ (Pytest Unit Tests)"]

    APP --> P1 & P2 & P3 & P4 & P5 & P6 & P7 & P8 & P9
    UI --> HLP
    UI --> SET
    HLP --> SIM & VAL & ENG & COST & ALR & STO
    SIM --> VAL
    VAL --> ENG & ALR & STO
    ENG --> COST
    STO <--> DATA
    TESTS -.-> CORE
```

## 3. Tech Stack & Dependencies

| Layer | Technology | Role |
| :--- | :--- | :--- |
| Language | Python 3 | Core application and simulation logic |
| UI Framework | Streamlit | Multipage web interface and sidebar navigation |
| Data Processing | Pandas | Tabular manipulation, aggregation, and CSV I/O |
| Visualization | Plotly / Streamlit charts | Interactive energy and cost charts |
| Persistence | CSV (`data/`) | Lightweight, human-readable local storage |
| Testing | Pytest (`tests/`) | Automated unit testing of `src/home_energy/` |

## 4. Design Principles & Constraints

- **Function-first simplicity:** Prefer plain, well-typed Python functions over unnecessary classes or heavy abstractions.
- **No duplicated business logic:** All calculations, validation, and alert rules live in `src/home_energy/`.
- **Software simulation only:** No physical sensors, ESP32 microcontrollers, MQTT brokers, databases, Docker containers, authentication, or AI/ML models.
- **Safety & transparency:** Every UI view and document clearly labels readings as simulated and costs as estimates.

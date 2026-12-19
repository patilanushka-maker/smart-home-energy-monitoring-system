# Multipage Application & Navigation

> *Phase 16 Status: `app.py` and all nine multipage Streamlit views (`01` through `09`) are implemented.*

## How to Launch

```bash
streamlit run app.py
```

Streamlit uses native multipage discovery for numbered `.py` files inside `pages/` and displays them in the left sidebar in order.

## Page Implementation Status

| # | Page Title | File Path | Status | Responsibility |
| :---: | :--- | :--- | :---: | :--- |
| — | Home Entry | `app.py` | **Implemented (Phase 8)** | Project introduction, simulation-only disclaimer, and sidebar navigation guidance. |
| 1 | Dashboard | `pages/01_Dashboard.py` | **Implemented (Phase 8)** | Simulated household overview, illustrative 1-hour energy & estimated INR cost (`₹8.00/kWh` default), simulated alert summary, appliance table, and on-demand refresh button (no CSV writes). |
| 2 | Live Monitoring | `pages/02_Live_Monitoring.py` | **Implemented (Phase 9)** | Simulated household power overview, all 7 appliances with rated-power utilization (%), household load contribution bar chart, simulation disclaimer, and on-demand refresh (no CSV writes or auto-loops). |
| 3 | Appliance Monitoring | `pages/03_Appliance_Monitoring.py` | **Implemented (Phase 10)** | Appliance selector dropdown, individual simulated power/rated usage/illustrative 1-hour energy & INR cost (`₹8.00/kWh` default), household consumption share %, 7-appliance comparison table & Plotly bar chart, and on-demand refresh (no CSV writes). |
| 4 | Energy Analytics | `pages/04_Energy_Analytics.py` | **Implemented (Phase 11)** | Read-only historical CSV analytics (`data/energy_readings.csv`) with UTC date & appliance filters, overview metrics, Plotly time-series trend, appliance-wise comparison table & bar chart, peak power (W) analysis, explicit 1-hour interval assumption, and empty-history guidance (never writes CSV). |
| 5 | Electricity Cost | `pages/05_Electricity_Cost.py` | **Implemented (Phase 12)** | Household & appliance-wise estimated INR cost breakdown (`₹8.00/kWh` illustrative flat default), Plotly cost bar chart, highest/lowest/largest-share highlights, formula explanation, and read-only historical CSV cost estimate (1-hour interval assumption, empty-history notice, never writes CSV). |
| 6 | Alerts & Notifications | `pages/06_Alerts_and_Notifications.py` | **Implemented (Phase 13)** | Simulated alert overview (total, WARNING, INFO, affected appliances), filterable alert table & cards, explanation of all 3 alert conditions and default thresholds (`2000 W`, `1200 W`, `50%`), manual refresh preserving prior snapshot for spike detection (no fake prior data, no external notifications, no CSV writes). |
| 7 | History & Reports | `pages/07_History_and_Reports.py` | **Implemented (Phase 14)** | Read-only historical CSV viewer (`data/energy_readings.csv`) with UTC date, appliance, and status filters, overview metrics (1-hour interval & `₹8.00/kWh` default), filtered table, 3 Plotly charts (Power W trend, Energy kWh, Cost ₹), explicit `smart_home_energy_history_report.csv` download, and empty-history guidance (never writes CSV). |
| 8 | Settings | `pages/08_Settings.py` | **Implemented (Phase 15)** | Session-based configuration (`st.session_state`) for illustrative electricity tariff (`₹8.00/kWh` default) and simulated alert thresholds (`2000 W`, `1200 W`, `50%` defaults) with form-isolated Save Settings, Reset to Defaults, active summary cards, and cross-page application (no file persistence). |
| 9 | About Project | `pages/09_About_Project.py` | **Implemented (Phase 16)** | Project introduction, objectives, summary of all 9 implemented pages, verified technology stack (`requirements.txt`), architecture overview, simulation/calculation assumptions, intentional scope boundaries, learning outcomes, and safety disclaimer. |

## Dashboard Assumptions & Disclaimers

- **Simulated Data Only:** No physical sensors, real meters, or appliance switching hardware are connected.
- **Illustrative 1-Hour Energy Estimate:** Uses instantaneous simulated power assuming constant draw over a 1-hour interval — not actual daily consumption.
- **Illustrative Flat Tariff:** Uses `DEFAULT_TARIFF_INR_PER_KWH = 8.0` (`₹8.00/kWh`) as an example only — not an official tariff or actual utility bill.
- **No Automatic Persistence:** Refreshing the Dashboard updates `st.session_state` in memory only and does not write to `data/energy_readings.csv`.

# Modules & Internal Workings

> *Phase 15 Status: Core modules, `settings.py`, page helpers (`dashboard.py` through `history_reports.py`), `app.py`, pages `01`–`08`, and their unit test suites are implemented. Only page `09` remains an empty placeholder.*

## 1. Application Entry Point

- **`app.py`** — Streamlit entry point (`streamlit run app.py`). Configures wide layout, displays project introduction and simulation-only disclaimers, and guides users to Streamlit's native sidebar navigation. (**Implemented in Phase 8**)

## 2. Core Package (`src/home_energy/`)

All shared business logic resides inside `src/home_energy/` as simple, testable Python functions with no Streamlit UI dependencies.

| Module | File Path | Planned Responsibility | Current Status |
| :--- | :--- | :--- | :--- |
| Package Init | `src/home_energy/__init__.py` | Package metadata (`__version__ = "0.1.0"`) | Implemented (Phase 1) |
| Simulator | `src/home_energy/simulator.py` | Generate simulated household appliance readings and basic snapshots | **Implemented (Phase 2)** |
| Validation | `src/home_energy/validation.py` | Validate schemas, types, bounds, and convert readings to DataFrame | **Implemented (Phase 3)** |
| Energy | `src/home_energy/energy.py` | Compute simulated energy consumption in kWh for appliances and household | **Implemented (Phase 4)** |
| Cost | `src/home_energy/cost.py` | Compute estimated electricity costs (INR) from simulated kWh and flat tariff | **Implemented (Phase 5)** |
| Alerts | `src/home_energy/alerts.py` | Evaluate simulated readings against configurable thresholds and power-spike rules | **Implemented (Phase 6)** |
| Storage | `src/home_energy/storage.py` | Append, load, validate, and filter simulated readings in local CSV files | **Implemented (Phase 7)** |
| Dashboard Helper | `src/home_energy/dashboard.py` | Assemble validated Dashboard metrics, 1-hour energy/cost estimates, alerts, and appliance table | **Implemented (Phase 8)** |
| Live Monitoring Helper | `src/home_energy/live_monitoring.py` | Assemble validated Live Monitoring readings, rated power usage %, and household load share % | **Implemented (Phase 9)** |
| Appliance Monitoring Helper | `src/home_energy/appliance_monitoring.py` | Assemble per-appliance simulated details, 1-hour energy/cost estimates, load share %, and comparison table | **Implemented (Phase 10)** |
| Energy Analytics Helper | `src/home_energy/energy_analytics.py` | Load historical CSV readings (read-only), filter by date/appliance, and compute trends, comparisons, and peak power | **Implemented (Phase 11)** |
| Electricity Cost Helper | `src/home_energy/electricity_cost.py` | Assemble household & appliance cost breakdowns, cost highlights, and read-only historical cost estimates (`₹8.00/kWh` default) | **Implemented (Phase 12)** |
| Alert Monitoring Helper | `src/home_energy/alert_monitoring.py` | Evaluate simulated alerts, preserve previous snapshot for spike detection, and filter alerts by severity, type, or appliance | **Implemented (Phase 13)** |
| History & Reports Helper | `src/home_energy/history_reports.py` | Load & filter saved CSV history (read-only), compute report summaries/charts, and serialize in-memory CSV exports | **Implemented (Phase 14)** |
| Settings | `src/home_energy/settings.py` | Session-based configuration defaults, strict validation, updates, and reset for tariff & alert thresholds | **Implemented (Phase 15)** |

### `src/home_energy/simulator.py` — Function Reference

- `get_default_appliance_profiles() -> list[dict]` — Returns fresh copies of the 7 default illustrative appliance profiles.
- `validate_appliance_profile(appliance: dict) -> None` — Validates required keys, non-empty strings, numeric positive `rated_power_w`, and valid `status` (`"ON"` or `"OFF"`).
- `generate_appliance_reading(appliance, *, rng=None, seed=None, timestamp=None) -> dict` — Generates one standardized simulated reading with timezone-aware ISO-8601 timestamp, bounded non-negative `power_w` (`0.0` when `OFF`), and `data_source="simulated"`.
- `generate_all_appliance_readings(appliances=None, *, seed=None, timestamp=None) -> list[dict]` — Generates readings for all given (or default) appliances using one shared timestamp and seeded `random.Random` stream.
- `generate_household_snapshot(appliances=None, *, seed=None, timestamp=None) -> dict` — Generates all readings plus basic summary totals (`total_rated_power_w`, `total_current_power_w`, `appliance_count`, `appliances_on`, `appliances_off`).

### `src/home_energy/validation.py` — Function Reference

- `validate_reading(reading: dict) -> None` — Validates a single simulated reading without mutating it. Checks required fields (`timestamp`, `appliance_id`, `appliance_name`, `rated_power_w`, `power_w`, `status`, `data_source`), non-empty ID/name strings, timezone-aware ISO-8601 `timestamp`, finite positive `rated_power_w`, finite `power_w` in `[0, rated_power_w]` (rejecting booleans), exact `status` (`"ON"` or `"OFF"`), `OFF` → `power_w == 0`, `ON` → `power_w > 0`, and `data_source == "simulated"`. Raises `TypeError` or `ValueError` on invalid input; never silently corrects data.
- `validate_readings(readings: list[dict]) -> dict` — Validates every reading in a list without mutating inputs. Supports an empty list and returns `{"is_valid": bool, "total_count": int, "valid_count": int, "invalid_count": int, "errors": [{"index": int, "reason": str}, ...]}`. Raises `TypeError` if `readings` is not a list.
- `readings_to_dataframe(readings: list[dict]) -> pd.DataFrame` — Calls `validate_readings()` first and raises `ValueError` with failing indices/reasons if invalid. Returns a Pandas DataFrame with exact `REQUIRED_READING_FIELDS` columns and numeric `rated_power_w`/`power_w` columns (or an empty DataFrame with those columns for `[]`).

### `src/home_energy/energy.py` — Function Reference

- **Formula:** `Energy (kWh) = Power (W) * Duration (hours) / 1000`, rounded to 6 decimal places (`ENERGY_PRECISION = 6`).
- **Units:** `power_w` in Watts (W), `duration_hours` in hours (h), `energy_kwh` in kilowatt-hours (kWh).
- **Simplified Simulation Assumption:** `calculate_household_energy()` assumes all readings in the list represent constant simulated power values over the same `duration_hours`. This is a simplified software simulation model and does **not** represent continuous real-world electrical metering.
- `calculate_energy_kwh(power_w, duration_hours) -> float` — Rejects booleans, non-numeric, negative, `NaN`, and infinite inputs. Returns `0.0` when power or duration is zero.
- `calculate_appliance_energy(reading: dict, duration_hours) -> dict` — Validates `reading` via `validate_reading()`, does not modify input, and returns `{"appliance_id", "appliance_name", "power_w", "duration_hours", "energy_kwh", "data_source": "simulated"}`.
- `calculate_household_energy(readings: list[dict], duration_hours) -> dict` — Validates all readings via `validate_readings()`, supports `[]` (returning `0.0` total energy), does not modify inputs, and returns `{"appliance_count", "duration_hours", "total_energy_kwh", "appliances", "data_source": "simulated"}`.

### `src/home_energy/cost.py` — Function Reference

- **Formula:** `Cost (INR) = Energy (kWh) * Tariff (INR/kWh)`, rounded to 2 decimal places (`COST_PRECISION = 2`).
- **Units:** `energy_kwh` in kilowatt-hours (kWh), `rate_per_kwh` in INR per kWh (`₹/kWh`), `estimated_cost_inr` in Indian Rupees (INR / `₹`).
- **Default Tariff Assumption:** `DEFAULT_TARIFF_INR_PER_KWH = 8.0` (`₹8.00/kWh`) is an illustrative default only — not an official or universal tariff. Actual electricity tariffs vary by location, utility provider, consumer category, and billing rules.
- **Flat-Tariff Limitation:** Uses a single flat tariff rate and does **not** model slab billing, time-of-day tariffs, taxes, fixed charges, or utility-specific rules. All outputs are **simulated estimates**, not actual electricity bills.
- `calculate_electricity_cost(energy_kwh, rate_per_kwh=DEFAULT_TARIFF_INR_PER_KWH) -> float` — Rejects booleans, non-numeric, negative, `NaN`, and infinite inputs. Returns `0.0` when energy or rate is zero.
- `calculate_appliance_cost(appliance_energy: dict, rate_per_kwh=DEFAULT_TARIFF_INR_PER_KWH) -> dict` — Validates a Phase 4 appliance energy dict without mutating it and returns `{"appliance_id", "appliance_name", "energy_kwh", "rate_per_kwh", "estimated_cost_inr", "data_source": "simulated"}`.
- `calculate_household_cost(household_energy: dict, rate_per_kwh=DEFAULT_TARIFF_INR_PER_KWH) -> dict` — Validates a Phase 4 household energy summary (supporting empty appliance lists) without mutating it, computes per-appliance costs, sums them consistently into `total_estimated_cost_inr`, and returns `{"appliance_count", "rate_per_kwh", "total_energy_kwh", "total_estimated_cost_inr", "appliances", "data_source": "simulated"}`.

### `src/home_energy/alerts.py` — Function Reference

- **Illustrative Default Thresholds (not electrical safety limits):**
  - `DEFAULT_HOUSEHOLD_HIGH_POWER_W = 2000.0` (W)
  - `DEFAULT_APPLIANCE_HIGH_POWER_W = 1200.0` (W)
  - `DEFAULT_POWER_SPIKE_PERCENT = 50.0` (%)
- **Alert Types & Severities:**
  - `HOUSEHOLD_HIGH_POWER` (`severity="WARNING"`) — Total simulated household power strictly exceeds `household_threshold_w`.
  - `APPLIANCE_HIGH_POWER` (`severity="WARNING"`) — An individual appliance's simulated power strictly exceeds `appliance_threshold_w`.
  - `APPLIANCE_POWER_SPIKE` (`severity="INFO"`) — An appliance's simulated power increased by strictly more than `spike_percent`% compared to its previous reading (matched by `appliance_id`; unmatched appliances and previous power `== 0 W` are safely skipped).
- **Alert Record Schema:** `alert_id`, `alert_type`, `severity`, `message`, `timestamp` (timezone-aware ISO-8601), `appliance_id`, `appliance_name`, `current_power_w`, `threshold`, `data_source="simulated"`.
- **Limitations:** No standby/vampire-power detection (OFF appliances draw `0.0 W` in the simulator), no real electrical fault or equipment malfunction detection, and no external notification delivery (email/SMS/push). Alerts are structured in-memory records only.
- **Functions:**
  - `check_household_high_power(readings, threshold_w=2000.0) -> list[dict]`
  - `check_appliance_high_power(readings, threshold_w=1200.0) -> list[dict]`
  - `check_power_spikes(current_readings, previous_readings, spike_percent=50.0) -> list[dict]`
  - `evaluate_alerts(readings, *, previous_readings=None, household_threshold_w=2000.0, appliance_threshold_w=1200.0, spike_percent=50.0) -> list[dict]` — Runs all applicable checks, validates thresholds and readings, deduplicates by `(alert_type, appliance_id)`, and preserves all input lists.

### `src/home_energy/storage.py` — Function Reference

- **Default Path & Schema:** `DEFAULT_CSV_PATH = Path("data") / "energy_readings.csv"`, with exact 7-column order `CSV_COLUMNS = ("timestamp", "appliance_id", "appliance_name", "rated_power_w", "power_w", "status", "data_source")`. All stored records are software-simulated.
- **No Automatic Writes:** Importing `storage.py` never creates directories or writes files.
- `save_readings(readings: list[dict], file_path=DEFAULT_CSV_PATH) -> int` — Validates the entire batch via Phase 3 `validate_readings()` before touching the filesystem (rejecting invalid batches with zero partial writes). Empty lists safely return `0` without creating files. Creates missing parent directories, writes the header only when creating a new/empty file, appends rows without overwriting existing records, and preserves input immutability.
- `save_reading(reading: dict, file_path=DEFAULT_CSV_PATH) -> int` — Convenience wrapper calling `save_readings([reading], file_path=file_path)`.
- `load_readings(file_path=DEFAULT_CSV_PATH) -> pd.DataFrame` — Returns an empty DataFrame with `CSV_COLUMNS` when the file is missing, 0-byte, or header-only. Validates header, column count, numeric parsing, and Phase 3 reading rules on all loaded rows (raising `ValueError` on corrupted/invalid CSVs without silent repair), preserving numeric `rated_power_w`/`power_w` and timezone-aware ISO-8601 timestamps.
- `filter_readings(df: pd.DataFrame, *, appliance_id=None, start_time=None, end_time=None) -> pd.DataFrame` — Filters by any combination of `appliance_id` and inclusive timezone-aware `start_time`/`end_time` boundaries. Rejects naive timestamps and `start_time > end_time`. Returns a fresh DataFrame copy (or an empty DataFrame with `CSV_COLUMNS` if no rows match) without mutating `df`.

### `src/home_energy/dashboard.py` — Function Reference

- **Defaults:** `DEFAULT_DASHBOARD_DURATION_HOURS = 1.0` (illustrative 1-hour constant-power interval) and `DEFAULT_TARIFF_INR_PER_KWH = 8.0` (`₹8.00/kWh`, illustrative flat tariff).
- `build_dashboard_data(*, seed=None, duration_hours=1.0, rate_per_kwh=8.0) -> dict` — Orchestrates `generate_household_snapshot()`, `validate_readings()`, `calculate_household_energy()`, `calculate_household_cost()`, and `evaluate_alerts()` without duplicating logic or writing to CSV files. Returns household overview, 1-hour energy summary, estimated INR cost summary, alert counts/messages, and a formatted appliance table DataFrame (`APPLIANCE_TABLE_COLUMNS`).

### `src/home_energy/live_monitoring.py` — Function Reference

- `build_live_monitoring_from_readings(readings, *, timestamp=None) -> dict` — Validates readings via Phase 3 `validate_readings()`, computes household totals and per-appliance `Rated Power Used (%)` (0% when OFF) and `Household Load Share (%)` (0% when total household power is 0 W, avoiding division by zero), and returns a formatted DataFrame (`LIVE_TABLE_COLUMNS`).
- `build_live_monitoring_data(*, seed=None, appliances=None) -> dict` — Calls `generate_household_snapshot()` and `build_live_monitoring_from_readings()` without writing to CSV files.

### `src/home_energy/appliance_monitoring.py` — Function Reference

- **Defaults:** `DEFAULT_APPLIANCE_DURATION_HOURS = 1.0` (illustrative 1-hour constant-power interval) and `DEFAULT_TARIFF_INR_PER_KWH = 8.0` (`₹8.00/kWh`, illustrative flat tariff).
- `build_appliance_monitoring_from_readings(readings, *, timestamp=None, duration_hours=1.0, rate_per_kwh=8.0) -> dict` — Reuses `build_live_monitoring_from_readings()`, `calculate_household_energy()`, and `calculate_household_cost()` to assemble per-appliance details (`appliances_by_name`) and the 7-appliance comparison DataFrame (`COMPARISON_TABLE_COLUMNS`) without duplicating calculations or writing to CSV.
- `build_appliance_monitoring_data(*, seed=None, appliances=None, duration_hours=1.0, rate_per_kwh=8.0) -> dict` — Generates a fresh simulated household snapshot and builds the Appliance Monitoring payload.
- `get_appliance_details(monitoring_data, appliance_name) -> dict` — Safely returns a copy of the selected appliance's simulated details, raising `ValueError` / `TypeError` on missing or invalid selections.

### `src/home_energy/energy_analytics.py` — Function Reference

- **Data Source & Read-Only Guarantee:** Reads historical simulated CSV records via `storage.load_readings()` and filters via `storage.filter_readings()`. Never writes to CSV or fabricates missing history.
- **Interval Assumption:** `DEFAULT_ANALYTICS_INTERVAL_HOURS = 1.0` — because CSV timestamps alone do not guarantee a continuous real-world metering duration, each recorded power reading is evaluated over an explicit illustrative 1-hour constant-power interval using `energy.calculate_energy_kwh()`.
- `build_energy_analytics_from_df(df, *, appliance_id=None, start_time=None, end_time=None, interval_hours=1.0) -> dict` — Aggregates simultaneous readings by timestamp for chronological trend and peak power analysis (W vs. kWh), computes appliance-wise totals over the exact same filtered dataset, and handles empty datasets, zero-power readings, and invalid date ranges safely.
- `load_energy_analytics(*, file_path=DEFAULT_CSV_PATH, appliance_id=None, start_time=None, end_time=None, interval_hours=1.0) -> dict` — Loads historical CSV read-only and returns the analytics payload plus `raw_record_count`.

### `src/home_energy/electricity_cost.py` — Function Reference

- **Formula & Default Tariff:** Uses `Estimated Cost (₹) = Energy (kWh) × Tariff (₹/kWh)` with `DEFAULT_TARIFF_INR_PER_KWH = 8.0` (`₹8.00/kWh`, illustrative only — not an official utility tariff). Never writes to CSV.
- `build_snapshot_cost_from_readings(readings, *, timestamp=None, duration_hours=1.0, rate_per_kwh=8.0) -> dict` — Reuses `validate_readings()`, `calculate_household_energy()`, and `calculate_household_cost()` to produce the appliance breakdown DataFrame (`COST_BREAKDOWN_COLUMNS`), safe cost share percentages (`0.0%` on zero total cost), and highest/lowest/largest-share highlights.
- `build_snapshot_cost_data(*, seed=None, appliances=None, duration_hours=1.0, rate_per_kwh=8.0) -> dict` — Generates a fresh simulated household snapshot and computes estimated costs.
- `build_historical_cost_data(*, file_path=DEFAULT_CSV_PATH, interval_hours=1.0, rate_per_kwh=8.0) -> dict` — Loads stored CSV history read-only via `load_energy_analytics()` using the documented 1-hour-per-recorded-interval assumption and calculates estimated historical cost via `calculate_electricity_cost()`. Safely handles missing/empty history without fabricating data.

### `src/home_energy/alert_monitoring.py` — Function Reference

- **Reuses:** `simulator.generate_household_snapshot()`, `validation.validate_readings()`, and `alerts.evaluate_alerts()` with default illustrative thresholds (`2000 W` household, `1200 W` individual appliance, `50%` power spike). Never writes to CSV or sends external notifications.
- `build_alert_monitoring_from_readings(current_readings, *, previous_readings=None, ...) -> dict` — Validates readings, evaluates all three simulated alert rules (`HOUSEHOLD_HIGH_POWER`, `APPLIANCE_HIGH_POWER`, `APPLIANCE_POWER_SPIKE`), and returns overview counts (`total_alerts`, `warning_count`, `info_count`, `affected_appliance_count`), threshold summary, alert list, and formatted DataFrame (`ALERT_TABLE_COLUMNS`).
- `build_alert_monitoring_data(*, previous_readings=None, seed=None, appliances=None) -> dict` — Generates a fresh simulated snapshot and evaluates alerts.
- `refresh_alert_monitoring_data(existing_state, *, seed=None, appliances=None) -> dict` — Preserves `existing_state["current_readings"]` as `previous_readings` for accurate power-spike detection without fabricating prior data when `existing_state is None`.
- `filter_alerts(alerts, *, severity="All", alert_type="All", appliance_name="All") -> list[dict]` — Validates filter options and returns a filtered copy of the alert list.
- `alerts_to_dataframe(alerts) -> pd.DataFrame` — Converts any alert list into a clean display DataFrame with units.

### `src/home_energy/history_reports.py` — Function Reference

- **Read-Only Guarantee & Assumptions:** Reads previously saved simulated CSV records via `storage.load_readings()` and filters via `storage.filter_readings()`. Evaluates each recorded reading over the documented illustrative **1.0-hour** interval (`DEFAULT_ANALYTICS_INTERVAL_HOURS`) at `DEFAULT_TARIFF_INR_PER_KWH = 8.0`. Never writes to `data/energy_readings.csv` or fabricates historical records.
- `build_history_report_from_df(df, *, appliance_id=None, status="All", start_time=None, end_time=None, interval_hours=1.0, rate_per_kwh=8.0) -> dict` — Filters without mutating `df`, reuses `energy_analytics.build_energy_analytics_from_df()`, `energy.calculate_energy_kwh()`, and `cost.calculate_electricity_cost()`, and returns overview metrics (`total_records`, `total_energy_kwh`, `average_energy_per_record_kwh`, `total_estimated_cost_inr`), `history_table` (`HISTORY_TABLE_COLUMNS`), `power_trend_df`, and `appliance_summary_df`.
- `load_history_report(*, file_path=DEFAULT_CSV_PATH, ...) -> dict` — Loads stored CSV history (read-only; rejects malformed/invalid CSVs via Phase 3/7 validation) and delegates to `build_history_report_from_df()`.
- `export_report_to_csv_string(history_table) -> str` — Serializes the filtered report table to an in-memory CSV string for Streamlit download (`smart_home_energy_history_report.csv`) without touching disk.

### `src/home_energy/settings.py` — Function Reference

- **Defaults Reused (Never Modified):** `tariff_inr_per_kwh = 8.0` (`cost.DEFAULT_TARIFF_INR_PER_KWH`), `household_high_power_w = 2000.0` (`alerts.DEFAULT_HOUSEHOLD_HIGH_POWER_W`), `appliance_high_power_w = 1200.0` (`alerts.DEFAULT_APPLIANCE_HIGH_POWER_W`), `power_spike_percent = 50.0` (`alerts.DEFAULT_POWER_SPIKE_PERCENT`).
- **Session-Only Storage:** Stored under `st.session_state["app_settings"]` (`SETTINGS_SESSION_KEY`). Settings do not persist across application restarts and never write to CSV or project files.
- `get_default_settings() -> dict[str, float]` — Returns a fresh copy of the 4 project defaults.
- `validate_settings(config: dict) -> dict[str, float]` — Rejects missing keys, non-dicts, booleans, strings, `None`, `<= 0`, `NaN`, and `±inf` without silently replacing invalid inputs.
- `update_settings(current_settings, updates) -> dict[str, float]` — Validates and returns a new merged settings dict without mutating inputs.
- `reset_settings() -> dict[str, float]` — Restores and returns the original project defaults.
- `get_active_settings(session_state=None) -> dict[str, float]` — Reads validated active settings from `st.session_state` or falls back to defaults.

## 3. Automated Tests (`tests/`)

- **`tests/__init__.py`** — Marks the test directory for `pytest`.
- **`tests/test_simulator.py`** — Unit tests for `simulator.py`.
- **`tests/test_validation.py`** — Unit tests for `validation.py`.
- **`tests/test_energy.py`** — Unit tests for `energy.py`.
- **`tests/test_cost.py`** — Unit tests for `cost.py`.
- **`tests/test_alerts.py`** — Unit tests for `alerts.py`.
- **`tests/test_storage.py`** — Unit tests for `storage.py`.
- **`tests/test_dashboard.py`** — Unit tests for `dashboard.py`.
- **`tests/test_live_monitoring.py`** — Unit tests for `live_monitoring.py`.
- **`tests/test_appliance_monitoring.py`** — Unit tests for `appliance_monitoring.py`.
- **`tests/test_energy_analytics.py`** — Unit tests for `energy_analytics.py`.
- **`tests/test_electricity_cost.py`** — Unit tests for `electricity_cost.py`.
- **`tests/test_alert_monitoring.py`** — Unit tests for `alert_monitoring.py`.
- **`tests/test_history_reports.py`** — Unit tests for `history_reports.py`.
- **`tests/test_settings.py`** — Unit tests for `settings.py` and cross-page cost/alert integration covering defaults, custom tariff/thresholds, invalid value rejection, update/reset, immutability, session retrieval, and CSV write-safety.

# Simulated Data & Schema

> *Phase 2 Status: Simulator profiles and reading schema implemented in `src/home_energy/simulator.py`. No real personal or household electricity data is used.*

## 1. Data Source Policy & Limitations

- All readings are **synthetically generated** in software by `src/home_energy/simulator.py` and tagged with `data_source="simulated"`.
- Power ratings listed below are **illustrative example values** for educational simulation only — they are **not** measured manufacturer specifications or certified electrical ratings.
- The simulator models instantaneous power variation using a bounded random load factor (`35%` to `100%` of rated power when `ON`, and `0.0 W` when `OFF`). It does not yet model time-of-day duty cycles, startup surges, power factor, or voltage/current waveforms.
- No physical hardware, smart meters, or real household electricity bills are connected or stored.

## 2. Default Appliance Profiles (Illustrative)

| Appliance ID | Appliance Name | Rated Power (W) | Default Status | Initial `power_w` (W) |
| :--- | :--- | :---: | :---: | :---: |
| `fan_01` | Fan | `75.0` | `ON` | `0.0` |
| `tv_01` | Television | `120.0` | `OFF` | `0.0` |
| `fridge_01` | Refrigerator | `150.0` | `ON` | `0.0` |
| `ac_01` | Air Conditioner | `1500.0` | `ON` | `0.0` |
| `washer_01` | Washing Machine | `500.0` | `OFF` | `0.0` |
| `lights_01` | Lights | `60.0` | `ON` | `0.0` |
| `laptop_01` | Laptop | `65.0` | `ON` | `0.0` |

## 3. Generated Reading Data Structure

Every reading returned by `generate_appliance_reading()` and `generate_all_appliance_readings()` uses this exact dictionary schema:

| Field | Type | Unit / Format | Description |
| :--- | :--- | :--- | :--- |
| `timestamp` | `str` | ISO-8601 (timezone-aware, UTC default) | Timestamp when the simulated reading was generated |
| `appliance_id` | `str` | Identifier | Unique identifier for the simulated appliance |
| `appliance_name` | `str` | Display name | Human-readable appliance name |
| `rated_power_w` | `float` | Watts (W) | Configured illustrative rated power (`> 0`) |
| `power_w` | `float` | Watts (W) | Simulated current power draw (`0.0` when `OFF`; `0.0 <= power_w <= rated_power_w`) |
| `status` | `str` | `"ON"` or `"OFF"` | Operating state of the simulated appliance |
| `data_source` | `str` | `"simulated"` | Constant marker identifying the reading as software-simulated |

## 4. Household Snapshot Structure

`generate_household_snapshot()` returns a dictionary containing:

- `timestamp` (`str`): Timezone-aware ISO-8601 snapshot timestamp.
- `data_source` (`str`): Always `"simulated"`.
- `readings` (`list[dict]`): List of standardized reading dictionaries for all appliances.
- `summary` (`dict`): Basic power and count totals only:
  - `total_rated_power_w` (`float`)
  - `total_current_power_w` (`float`)
  - `appliance_count` (`int`)
  - `appliances_on` (`int`)
  - `appliances_off` (`int`)

## 5. Local CSV Storage Format (Phase 7)

- **Default File Path:** `data/energy_readings.csv` (configurable via `file_path` parameter in `src/home_energy/storage.py`).
- **Simulated Data Only:** Every row stored in CSV represents a software-simulated reading (`data_source="simulated"`), not a real electricity meter measurement.
- **Exact Column Order:** `timestamp,appliance_id,appliance_name,rated_power_w,power_w,status,data_source`
- **Write Policy:** Files are created or appended **only** when `save_readings()` / `save_reading()` is explicitly called (never on module import or app startup). Runtime CSV files in `data/` are excluded from Git via `.gitignore`.

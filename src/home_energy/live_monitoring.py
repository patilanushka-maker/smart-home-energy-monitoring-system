"""Reusable data helpers for the Live Monitoring Streamlit page.

Combines Phase 2 (simulator) and Phase 3 (validation) without duplicating
business logic or writing to CSV storage. All readings are software-simulated.
"""

from typing import Any

import pandas as pd

from home_energy.simulator import generate_household_snapshot
from home_energy.validation import EXPECTED_DATA_SOURCE, validate_readings

LIVE_TABLE_COLUMNS: tuple[str, ...] = (
    "Appliance Name",
    "Status",
    "Current Simulated Power (W)",
    "Rated Power (W)",
    "Rated Power Used (%)",
    "Household Load Share (%)",
)


def build_live_monitoring_from_readings(
    readings: list[dict[str, Any]],
    *,
    timestamp: str | None = None,
) -> dict[str, Any]:
    """Validate readings and build the Live Monitoring view payload.

    Safely handles OFF appliances (0.0% usage) and zero total household power
    (0.0% load share for all appliances without division errors).

    Raises:
        TypeError: If ``readings`` is not a list.
        ValueError: If any reading fails Phase 3 validation.
    """
    validation_result = validate_readings(readings)
    if not validation_result["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}"
            for err in validation_result["errors"]
        )
        raise ValueError(f"Invalid readings for live monitoring: {details}")

    total_rated_power_w = round(sum(float(r["rated_power_w"]) for r in readings), 2)
    total_current_power_w = round(sum(float(r["power_w"]) for r in readings), 2)
    appliance_count = len(readings)
    appliances_on = sum(1 for r in readings if r["status"] == "ON")
    appliances_off = sum(1 for r in readings if r["status"] == "OFF")

    rows: list[dict[str, Any]] = []
    for reading in readings:
        rated_power_w = round(float(reading["rated_power_w"]), 2)
        power_w = round(float(reading["power_w"]), 2)
        status = reading["status"]

        if status == "OFF" or rated_power_w <= 0.0:
            rated_usage_pct = 0.0
        else:
            rated_usage_pct = round(
                min(100.0, max(0.0, (power_w / rated_power_w) * 100.0)),
                2,
            )

        if total_current_power_w <= 0.0:
            load_share_pct = 0.0
        else:
            load_share_pct = round(
                min(100.0, max(0.0, (power_w / total_current_power_w) * 100.0)),
                2,
            )

        rows.append(
            {
                "Appliance Name": reading["appliance_name"],
                "Status": status,
                "Current Simulated Power (W)": power_w,
                "Rated Power (W)": rated_power_w,
                "Rated Power Used (%)": rated_usage_pct,
                "Household Load Share (%)": load_share_pct,
            }
        )

    appliance_table = pd.DataFrame(rows, columns=list(LIVE_TABLE_COLUMNS))
    resolved_timestamp = (
        timestamp
        if timestamp is not None
        else (readings[0]["timestamp"] if readings else "")
    )

    return {
        "timestamp": resolved_timestamp,
        "data_source": EXPECTED_DATA_SOURCE,
        "household_summary": {
            "total_rated_power_w": total_rated_power_w,
            "total_current_power_w": total_current_power_w,
            "appliance_count": appliance_count,
            "appliances_on": appliances_on,
            "appliances_off": appliances_off,
        },
        "appliance_table": appliance_table,
    }


def build_live_monitoring_data(
    *,
    seed: int | None = None,
    appliances: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    """Generate a fresh simulated household snapshot for Live Monitoring.

    Does not write to CSV files or modify persistent storage.
    """
    snapshot = generate_household_snapshot(appliances=appliances, seed=seed)
    return build_live_monitoring_from_readings(
        snapshot["readings"],
        timestamp=snapshot["timestamp"],
    )

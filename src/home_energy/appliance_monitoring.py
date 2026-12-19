"""Reusable data helpers for the Appliance Monitoring Streamlit page.

Combines existing core modules (simulator, validation, energy, cost, and
live_monitoring) without duplicating calculations or writing to CSV storage.
All readings, energy figures, and costs are software-simulated estimates.
"""

from typing import Any

import pandas as pd

from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_household_cost,
)
from home_energy.energy import calculate_household_energy
from home_energy.live_monitoring import build_live_monitoring_from_readings
from home_energy.simulator import generate_household_snapshot
from home_energy.validation import EXPECTED_DATA_SOURCE

DEFAULT_APPLIANCE_DURATION_HOURS: float = 1.0

COMPARISON_TABLE_COLUMNS: tuple[str, ...] = (
    "Appliance Name",
    "Status",
    "Current Simulated Power (W)",
    "Rated Power (W)",
    "Estimated 1-Hour Energy (kWh)",
)


def build_appliance_monitoring_from_readings(
    readings: list[dict[str, Any]],
    *,
    timestamp: str | None = None,
    duration_hours: float = DEFAULT_APPLIANCE_DURATION_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Build per-appliance details and comparison table from validated readings.

    Reuses ``build_live_monitoring_from_readings``, ``calculate_household_energy``,
    and ``calculate_household_cost`` without duplicating calculation logic.
    """
    live_data = build_live_monitoring_from_readings(readings, timestamp=timestamp)
    household_energy = calculate_household_energy(
        readings,
        duration_hours=duration_hours,
    )
    household_cost = calculate_household_cost(
        household_energy,
        rate_per_kwh=rate_per_kwh,
    )

    live_table = live_data["appliance_table"]
    live_by_name = {
        row["Appliance Name"]: row for _, row in live_table.iterrows()
    }
    energy_by_id = {
        item["appliance_id"]: item for item in household_energy["appliances"]
    }
    cost_by_id = {
        item["appliance_id"]: item for item in household_cost["appliances"]
    }

    appliance_names: list[str] = []
    appliances_by_name: dict[str, dict[str, Any]] = {}
    comparison_rows: list[dict[str, Any]] = []

    for reading in readings:
        appliance_id = reading["appliance_id"]
        appliance_name = reading["appliance_name"]
        live_row = live_by_name[appliance_name]
        energy_item = energy_by_id[appliance_id]
        cost_item = cost_by_id[appliance_id]

        detail = {
            "appliance_id": appliance_id,
            "appliance_name": appliance_name,
            "status": reading["status"],
            "power_w": float(live_row["Current Simulated Power (W)"]),
            "rated_power_w": float(live_row["Rated Power (W)"]),
            "rated_usage_pct": float(live_row["Rated Power Used (%)"]),
            "household_load_share_pct": float(live_row["Household Load Share (%)"]),
            "duration_hours": float(energy_item["duration_hours"]),
            "energy_kwh": float(energy_item["energy_kwh"]),
            "rate_per_kwh": float(cost_item["rate_per_kwh"]),
            "estimated_cost_inr": float(cost_item["estimated_cost_inr"]),
            "data_source": EXPECTED_DATA_SOURCE,
        }
        appliance_names.append(appliance_name)
        appliances_by_name[appliance_name] = detail
        comparison_rows.append(
            {
                "Appliance Name": appliance_name,
                "Status": reading["status"],
                "Current Simulated Power (W)": detail["power_w"],
                "Rated Power (W)": detail["rated_power_w"],
                "Estimated 1-Hour Energy (kWh)": detail["energy_kwh"],
            }
        )

    comparison_table = pd.DataFrame(
        comparison_rows,
        columns=list(COMPARISON_TABLE_COLUMNS),
    )

    return {
        "timestamp": live_data["timestamp"],
        "data_source": EXPECTED_DATA_SOURCE,
        "duration_hours": float(duration_hours),
        "rate_per_kwh": float(rate_per_kwh),
        "household_summary": live_data["household_summary"],
        "appliance_names": appliance_names,
        "appliances_by_name": appliances_by_name,
        "comparison_table": comparison_table,
    }


def build_appliance_monitoring_data(
    *,
    seed: int | None = None,
    appliances: list[dict[str, Any]] | None = None,
    duration_hours: float = DEFAULT_APPLIANCE_DURATION_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Generate a fresh simulated snapshot for the Appliance Monitoring page.

    Does not write to CSV files or modify persistent storage.
    """
    snapshot = generate_household_snapshot(appliances=appliances, seed=seed)
    return build_appliance_monitoring_from_readings(
        snapshot["readings"],
        timestamp=snapshot["timestamp"],
        duration_hours=duration_hours,
        rate_per_kwh=rate_per_kwh,
    )


def get_appliance_details(
    monitoring_data: dict[str, Any],
    appliance_name: str,
) -> dict[str, Any]:
    """Retrieve simulated details for a selected appliance name safely.

    Raises:
        TypeError: If ``monitoring_data`` is not a dictionary.
        ValueError: If ``appliance_name`` is empty or not present in the snapshot.
    """
    if not isinstance(monitoring_data, dict) or "appliances_by_name" not in monitoring_data:
        raise TypeError("monitoring_data must be a valid appliance monitoring dictionary.")

    if not isinstance(appliance_name, str) or not appliance_name.strip():
        raise ValueError("Selected appliance name must be a non-empty string.")

    appliances_by_name = monitoring_data["appliances_by_name"]
    if appliance_name not in appliances_by_name:
        raise ValueError(f"Appliance {appliance_name!r} was not found in the snapshot.")

    return dict(appliances_by_name[appliance_name])

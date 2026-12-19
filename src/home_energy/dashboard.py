"""Reusable data assembly helpers for the Streamlit Dashboard page.

Combines existing Phase 2–6 modules (simulator, validation, energy, cost,
and alerts) without duplicating business logic or writing to CSV storage.
All outputs are software-simulated estimates.
"""

from typing import Any

import pandas as pd

from home_energy.alerts import (
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
    SEVERITY_INFO,
    SEVERITY_WARNING,
    evaluate_alerts,
)
from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_household_cost,
)
from home_energy.energy import calculate_household_energy
from home_energy.simulator import generate_household_snapshot
from home_energy.validation import EXPECTED_DATA_SOURCE, validate_readings

DEFAULT_DASHBOARD_DURATION_HOURS: float = 1.0

APPLIANCE_TABLE_COLUMNS: tuple[str, ...] = (
    "Appliance Name",
    "Status",
    "Current Simulated Power (W)",
    "Rated Power (W)",
    "Estimated 1-Hour Energy (kWh)",
)


def build_dashboard_data(
    *,
    seed: int | None = None,
    duration_hours: float = DEFAULT_DASHBOARD_DURATION_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
    household_threshold_w: float = DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    appliance_threshold_w: float = DEFAULT_APPLIANCE_HIGH_POWER_W,
    spike_percent: float = DEFAULT_POWER_SPIKE_PERCENT,
) -> dict[str, Any]:
    """Build a complete simulated Dashboard payload using existing core modules.

    Does not write to CSV files or modify any persistent storage.

    Args:
        seed: Optional random seed for reproducible simulated snapshots.
        duration_hours: Illustrative constant-power interval in hours (default 1.0).
        rate_per_kwh: Illustrative flat tariff in INR/kWh (default ₹8.00/kWh).

    Returns:
        Dictionary containing simulated household overview, illustrative energy
        summary, estimated cost summary, alert summary, and appliance table DataFrame.
    """
    snapshot = generate_household_snapshot(seed=seed)
    readings = snapshot["readings"]

    validation_result = validate_readings(readings)
    if not validation_result["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}"
            for err in validation_result["errors"]
        )
        raise ValueError(f"Generated readings failed validation: {details}")

    household_energy = calculate_household_energy(
        readings,
        duration_hours=duration_hours,
    )
    household_cost = calculate_household_cost(
        household_energy,
        rate_per_kwh=rate_per_kwh,
    )
    alerts = evaluate_alerts(
        readings,
        household_threshold_w=household_threshold_w,
        appliance_threshold_w=appliance_threshold_w,
        spike_percent=spike_percent,
    )

    warning_count = sum(
        1 for alert in alerts if alert["severity"] == SEVERITY_WARNING
    )
    info_count = sum(
        1 for alert in alerts if alert["severity"] == SEVERITY_INFO
    )

    energy_by_id = {
        item["appliance_id"]: item["energy_kwh"]
        for item in household_energy["appliances"]
    }

    table_rows = [
        {
            "Appliance Name": reading["appliance_name"],
            "Status": reading["status"],
            "Current Simulated Power (W)": round(float(reading["power_w"]), 2),
            "Rated Power (W)": round(float(reading["rated_power_w"]), 2),
            "Estimated 1-Hour Energy (kWh)": energy_by_id[reading["appliance_id"]],
        }
        for reading in readings
    ]
    appliance_table = pd.DataFrame(
        table_rows,
        columns=list(APPLIANCE_TABLE_COLUMNS),
    )

    return {
        "timestamp": snapshot["timestamp"],
        "data_source": EXPECTED_DATA_SOURCE,
        "duration_hours": float(duration_hours),
        "rate_per_kwh": float(rate_per_kwh),
        "household_summary": snapshot["summary"],
        "energy_summary": {
            "total_energy_kwh": household_energy["total_energy_kwh"],
            "duration_hours": household_energy["duration_hours"],
            "data_source": household_energy["data_source"],
        },
        "cost_summary": {
            "total_estimated_cost_inr": household_cost["total_estimated_cost_inr"],
            "rate_per_kwh": household_cost["rate_per_kwh"],
            "data_source": household_cost["data_source"],
        },
        "alert_summary": {
            "total_alerts": len(alerts),
            "warning_count": warning_count,
            "info_count": info_count,
            "alerts": alerts,
            "data_source": EXPECTED_DATA_SOURCE,
        },
        "appliance_table": appliance_table,
    }

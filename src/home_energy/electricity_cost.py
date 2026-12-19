"""Reusable cost-view helpers for the Electricity Cost Streamlit page.

Combines existing core modules (simulator, validation, energy, cost, storage,
and energy_analytics) without duplicating calculations or writing to CSV.
All costs use the illustrative flat default tariff (DEFAULT_TARIFF_INR_PER_KWH)
and represent software-simulated estimates, not actual utility bills.
"""

from pathlib import Path
from typing import Any

import pandas as pd

from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_electricity_cost,
    calculate_household_cost,
)
from home_energy.energy import calculate_household_energy
from home_energy.energy_analytics import (
    DEFAULT_ANALYTICS_INTERVAL_HOURS,
    load_energy_analytics,
)
from home_energy.simulator import generate_household_snapshot
from home_energy.storage import DEFAULT_CSV_PATH
from home_energy.validation import EXPECTED_DATA_SOURCE, validate_readings

DEFAULT_COST_DURATION_HOURS: float = 1.0

COST_BREAKDOWN_COLUMNS: tuple[str, ...] = (
    "Appliance Name",
    "Current Simulated Power (W)",
    "Estimated Energy (kWh)",
    "Estimated Cost (₹)",
    "Share of Total Cost (%)",
)


def build_snapshot_cost_from_readings(
    readings: list[dict[str, Any]],
    *,
    timestamp: str | None = None,
    duration_hours: float = DEFAULT_COST_DURATION_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Build household & per-appliance estimated cost breakdown from readings.

    Reuses Phase 3 validation, Phase 4 energy calculations, and Phase 5 cost
    calculations. Handles zero total cost safely without division errors.
    """
    validation_result = validate_readings(readings)
    if not validation_result["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}"
            for err in validation_result["errors"]
        )
        raise ValueError(f"Invalid readings for electricity cost view: {details}")

    household_energy = calculate_household_energy(
        readings,
        duration_hours=duration_hours,
    )
    household_cost = calculate_household_cost(
        household_energy,
        rate_per_kwh=rate_per_kwh,
    )

    power_by_id = {
        reading["appliance_id"]: round(float(reading["power_w"]), 2)
        for reading in readings
    }
    total_cost = household_cost["total_estimated_cost_inr"]

    rows: list[dict[str, Any]] = []
    for item in household_cost["appliances"]:
        app_cost = float(item["estimated_cost_inr"])
        if total_cost <= 0.0:
            share_pct = 0.0
        else:
            share_pct = round(
                min(100.0, max(0.0, (app_cost / total_cost) * 100.0)),
                2,
            )

        rows.append(
            {
                "Appliance Name": item["appliance_name"],
                "Current Simulated Power (W)": power_by_id[item["appliance_id"]],
                "Estimated Energy (kWh)": float(item["energy_kwh"]),
                "Estimated Cost (₹)": app_cost,
                "Share of Total Cost (%)": share_pct,
            }
        )

    breakdown_df = pd.DataFrame(rows, columns=list(COST_BREAKDOWN_COLUMNS))
    if not breakdown_df.empty:
        breakdown_df = breakdown_df.sort_values(
            by=["Estimated Cost (₹)", "Appliance Name"],
            ascending=[False, True],
        ).reset_index(drop=True)

    if breakdown_df.empty:
        cost_summary = {
            "highest_cost_appliance": None,
            "lowest_cost_appliance": None,
            "largest_share_appliance": None,
        }
    else:
        highest_row = breakdown_df.iloc[0]
        lowest_idx = int(breakdown_df["Estimated Cost (₹)"].idxmin())
        lowest_row = breakdown_df.loc[lowest_idx]

        highest_info = {
            "appliance_name": str(highest_row["Appliance Name"]),
            "estimated_cost_inr": float(highest_row["Estimated Cost (₹)"]),
            "cost_share_pct": float(highest_row["Share of Total Cost (%)"]),
        }
        lowest_info = {
            "appliance_name": str(lowest_row["Appliance Name"]),
            "estimated_cost_inr": float(lowest_row["Estimated Cost (₹)"]),
            "cost_share_pct": float(lowest_row["Share of Total Cost (%)"]),
        }
        largest_share_info = highest_info if total_cost > 0.0 else None

        cost_summary = {
            "highest_cost_appliance": highest_info,
            "lowest_cost_appliance": lowest_info,
            "largest_share_appliance": largest_share_info,
        }

    resolved_timestamp = (
        timestamp
        if timestamp is not None
        else (readings[0]["timestamp"] if readings else "")
    )

    return {
        "timestamp": resolved_timestamp,
        "data_source": EXPECTED_DATA_SOURCE,
        "duration_hours": float(duration_hours),
        "rate_per_kwh": float(household_cost["rate_per_kwh"]),
        "appliance_count": household_cost["appliance_count"],
        "total_energy_kwh": household_cost["total_energy_kwh"],
        "total_estimated_cost_inr": total_cost,
        "breakdown_df": breakdown_df,
        "cost_summary": cost_summary,
    }


def build_snapshot_cost_data(
    *,
    seed: int | None = None,
    appliances: list[dict[str, Any]] | None = None,
    duration_hours: float = DEFAULT_COST_DURATION_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Generate a fresh simulated snapshot and compute estimated costs."""
    snapshot = generate_household_snapshot(appliances=appliances, seed=seed)
    return build_snapshot_cost_from_readings(
        snapshot["readings"],
        timestamp=snapshot["timestamp"],
        duration_hours=duration_hours,
        rate_per_kwh=rate_per_kwh,
    )


def build_historical_cost_data(
    *,
    file_path: str | Path = DEFAULT_CSV_PATH,
    interval_hours: float = DEFAULT_ANALYTICS_INTERVAL_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Load historical CSV records (read-only) and estimate cumulative cost.

    Uses ``energy_analytics.load_energy_analytics()`` with the documented
    one-hour-per-recorded-interval assumption and ``cost.calculate_electricity_cost()``.
    Never creates or modifies CSV files.
    """
    # Validate rate_per_kwh upfront even when history is empty.
    _ = calculate_electricity_cost(0.0, rate_per_kwh)
    analytics = load_energy_analytics(
        file_path=file_path,
        interval_hours=interval_hours,
    )

    if not analytics["has_data"]:
        return {
            "has_data": False,
            "data_source": EXPECTED_DATA_SOURCE,
            "interval_hours": analytics["interval_hours"],
            "rate_per_kwh": float(rate_per_kwh),
            "record_count": 0,
            "interval_count": 0,
            "period_start": None,
            "period_end": None,
            "total_energy_kwh": 0.0,
            "total_estimated_cost_inr": 0.0,
        }

    total_estimated_cost_inr = calculate_electricity_cost(
        analytics["total_energy_kwh"],
        rate_per_kwh,
    )

    return {
        "has_data": True,
        "data_source": EXPECTED_DATA_SOURCE,
        "interval_hours": analytics["interval_hours"],
        "rate_per_kwh": float(rate_per_kwh),
        "record_count": analytics["record_count"],
        "interval_count": analytics["interval_count"],
        "period_start": analytics["period_start"],
        "period_end": analytics["period_end"],
        "total_energy_kwh": analytics["total_energy_kwh"],
        "total_estimated_cost_inr": total_estimated_cost_inr,
    }

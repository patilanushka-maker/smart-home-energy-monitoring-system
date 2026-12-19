"""Reusable historical analytics helpers for the Energy Analytics page.

Reads historical simulated readings via ``home_energy.storage`` (read-only;
never writes CSV files) and calculates illustrative energy totals using
``home_energy.energy``. Because CSV timestamps alone do not establish a
continuous real-world metering duration, all energy totals use an explicit
illustrative per-reading interval assumption (default: 1.0 hour).
"""

from datetime import datetime
import math
from pathlib import Path
from typing import Any

import pandas as pd

from home_energy.energy import ENERGY_PRECISION, calculate_energy_kwh
from home_energy.storage import (
    DEFAULT_CSV_PATH,
    filter_readings,
    load_readings,
)
from home_energy.validation import EXPECTED_DATA_SOURCE

DEFAULT_ANALYTICS_INTERVAL_HOURS: float = 1.0

TREND_TABLE_COLUMNS: tuple[str, ...] = (
    "Timestamp",
    "Household Power (W)",
    "Estimated Energy (kWh)",
    "Reading Count",
)

APPLIANCE_COMPARISON_COLUMNS: tuple[str, ...] = (
    "Appliance Name",
    "Readings",
    "Average Power (W)",
    "Peak Power (W)",
    "Total Estimated Energy (kWh)",
)


def _validate_positive_interval(interval_hours: Any) -> float:
    """Validate that interval_hours is a finite, strictly positive number."""
    if isinstance(interval_hours, bool) or not isinstance(interval_hours, (int, float)):
        raise TypeError("interval_hours must be a numeric value (not bool).")
    if not math.isfinite(interval_hours) or interval_hours <= 0:
        raise ValueError("interval_hours must be a finite number greater than 0.")
    return float(interval_hours)


def _parse_sort_key(timestamp_str: str) -> datetime:
    """Parse an ISO-8601 timestamp string for chronological sorting."""
    normalized = (
        timestamp_str[:-1] + "+00:00"
        if timestamp_str.endswith("Z")
        else timestamp_str
    )
    return datetime.fromisoformat(normalized)


def build_energy_analytics_from_df(
    df: pd.DataFrame,
    *,
    appliance_id: str | None = None,
    start_time: str | datetime | None = None,
    end_time: str | datetime | None = None,
    interval_hours: float = DEFAULT_ANALYTICS_INTERVAL_HOURS,
) -> dict[str, Any]:
    """Compute historical simulated energy analytics from a loaded DataFrame.

    Args:
        df: Historical readings DataFrame loaded via ``storage.load_readings()``.
        appliance_id: Optional appliance ID filter.
        start_time: Optional inclusive timezone-aware start timestamp.
        end_time: Optional inclusive timezone-aware end timestamp.
        interval_hours: Illustrative constant-power duration assumed per recorded
            reading (default 1.0 hour).

    Returns:
        Dictionary containing overview metrics, chronological trend DataFrame,
        appliance-wise comparison DataFrame, and peak power analysis.
    """
    duration = _validate_positive_interval(interval_hours)
    filtered = filter_readings(
        df,
        appliance_id=appliance_id,
        start_time=start_time,
        end_time=end_time,
    )

    if filtered.empty:
        return {
            "has_data": False,
            "data_source": EXPECTED_DATA_SOURCE,
            "interval_hours": duration,
            "record_count": 0,
            "interval_count": 0,
            "period_start": None,
            "period_end": None,
            "total_energy_kwh": 0.0,
            "average_energy_per_interval_kwh": 0.0,
            "peak_power_w": 0.0,
            "peak_timestamp": None,
            "trend_df": pd.DataFrame(columns=list(TREND_TABLE_COLUMNS)),
            "appliance_comparison_df": pd.DataFrame(
                columns=list(APPLIANCE_COMPARISON_COLUMNS)
            ),
        }

    working = filtered.copy()
    working["estimated_energy_kwh"] = working["power_w"].map(
        lambda power: calculate_energy_kwh(float(power), duration)
    )

    # Group by timestamp to aggregate simultaneous appliance readings into household load.
    grouped_time = (
        working.groupby("timestamp", as_index=False)
        .agg(
            household_power_w=("power_w", "sum"),
            estimated_energy_kwh=("estimated_energy_kwh", "sum"),
            reading_count=("appliance_id", "count"),
        )
    )
    grouped_time["_sort_dt"] = grouped_time["timestamp"].map(_parse_sort_key)
    grouped_time = grouped_time.sort_values("_sort_dt").reset_index(drop=True)

    trend_df = pd.DataFrame(
        {
            "Timestamp": grouped_time["timestamp"],
            "Household Power (W)": grouped_time["household_power_w"].round(2),
            "Estimated Energy (kWh)": grouped_time["estimated_energy_kwh"].round(
                ENERGY_PRECISION
            ),
            "Reading Count": grouped_time["reading_count"].astype(int),
        },
        columns=list(TREND_TABLE_COLUMNS),
    )

    # Appliance-wise comparison over the exact same filtered dataset.
    grouped_app = (
        working.groupby("appliance_name", as_index=False)
        .agg(
            readings=("power_w", "count"),
            avg_power_w=("power_w", "mean"),
            peak_power_w=("power_w", "max"),
            total_energy_kwh=("estimated_energy_kwh", "sum"),
        )
        .sort_values(
            by=["total_energy_kwh", "appliance_name"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    appliance_comparison_df = pd.DataFrame(
        {
            "Appliance Name": grouped_app["appliance_name"],
            "Readings": grouped_app["readings"].astype(int),
            "Average Power (W)": grouped_app["avg_power_w"].round(2),
            "Peak Power (W)": grouped_app["peak_power_w"].round(2),
            "Total Estimated Energy (kWh)": grouped_app["total_energy_kwh"].round(
                ENERGY_PRECISION
            ),
        },
        columns=list(APPLIANCE_COMPARISON_COLUMNS),
    )

    total_energy_kwh = round(
        float(working["estimated_energy_kwh"].sum()),
        ENERGY_PRECISION,
    )
    interval_count = len(trend_df)
    average_energy_per_interval_kwh = round(
        total_energy_kwh / interval_count,
        ENERGY_PRECISION,
    )

    peak_idx = int(trend_df["Household Power (W)"].idxmax())
    peak_power_w = round(float(trend_df.loc[peak_idx, "Household Power (W)"]), 2)
    peak_timestamp = str(trend_df.loc[peak_idx, "Timestamp"])

    return {
        "has_data": True,
        "data_source": EXPECTED_DATA_SOURCE,
        "interval_hours": duration,
        "record_count": len(working),
        "interval_count": interval_count,
        "period_start": str(trend_df["Timestamp"].iloc[0]),
        "period_end": str(trend_df["Timestamp"].iloc[-1]),
        "total_energy_kwh": total_energy_kwh,
        "average_energy_per_interval_kwh": average_energy_per_interval_kwh,
        "peak_power_w": peak_power_w,
        "peak_timestamp": peak_timestamp,
        "trend_df": trend_df,
        "appliance_comparison_df": appliance_comparison_df,
    }


def load_energy_analytics(
    *,
    file_path: str | Path = DEFAULT_CSV_PATH,
    appliance_id: str | None = None,
    start_time: str | datetime | None = None,
    end_time: str | datetime | None = None,
    interval_hours: float = DEFAULT_ANALYTICS_INTERVAL_HOURS,
) -> dict[str, Any]:
    """Load historical simulated readings from CSV (read-only) and compute analytics."""
    raw_df = load_readings(file_path=file_path)
    analytics = build_energy_analytics_from_df(
        raw_df,
        appliance_id=appliance_id,
        start_time=start_time,
        end_time=end_time,
        interval_hours=interval_hours,
    )
    analytics["raw_record_count"] = len(raw_df)
    return analytics

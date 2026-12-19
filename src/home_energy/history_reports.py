"""Reusable read-only history and report helpers for History & Reports page.

Loads and filters previously saved simulated CSV readings via ``storage.py``,
reuses ``energy.py``, ``cost.py``, and ``energy_analytics.py`` for calculations,
and generates in-memory CSV report strings for explicit user download.
Never writes to ``data/energy_readings.csv`` or fabricates historical records.
"""

from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from home_energy.cost import (
    COST_PRECISION,
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_electricity_cost,
)
from home_energy.energy import ENERGY_PRECISION, calculate_energy_kwh
from home_energy.energy_analytics import (
    DEFAULT_ANALYTICS_INTERVAL_HOURS,
    TREND_TABLE_COLUMNS,
    build_energy_analytics_from_df,
)
from home_energy.storage import (
    DEFAULT_CSV_PATH,
    filter_readings,
    load_readings,
)
from home_energy.validation import EXPECTED_DATA_SOURCE, VALID_STATUSES

REPORT_EXPORT_FILENAME = "smart_home_energy_history_report.csv"

VALID_STATUS_FILTERS: tuple[str, ...] = ("All", *VALID_STATUSES)

HISTORY_TABLE_COLUMNS: tuple[str, ...] = (
    "Timestamp",
    "Appliance Name",
    "Status",
    "Power (W)",
    "Rated Power (W)",
    "Estimated Energy (kWh)",
    "Estimated Cost (₹)",
    "Data Source",
)

APPLIANCE_SUMMARY_COLUMNS: tuple[str, ...] = (
    "Appliance Name",
    "Readings",
    "Total Estimated Energy (kWh)",
    "Total Estimated Cost (₹)",
)


def _parse_sort_key(timestamp_str: str) -> datetime:
    """Parse an ISO-8601 timestamp string for chronological ordering."""
    normalized = (
        timestamp_str[:-1] + "+00:00"
        if timestamp_str.endswith("Z")
        else timestamp_str
    )
    return datetime.fromisoformat(normalized)


def build_history_report_from_df(
    df: pd.DataFrame,
    *,
    appliance_id: str | None = None,
    status: str = "All",
    start_time: str | datetime | None = None,
    end_time: str | datetime | None = None,
    interval_hours: float = DEFAULT_ANALYTICS_INTERVAL_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Filter historical DataFrame and compute overview, charts, and report table.

    Does not modify ``df`` and never writes to CSV storage.
    """
    if status not in VALID_STATUS_FILTERS:
        raise ValueError(
            f"status filter must be one of {VALID_STATUS_FILTERS}, got {status!r}."
        )

    # Validate tariff upfront even if filtered result is empty.
    _ = calculate_electricity_cost(0.0, rate_per_kwh)

    filtered = filter_readings(
        df,
        appliance_id=appliance_id,
        start_time=start_time,
        end_time=end_time,
    )
    if status != "All" and not filtered.empty:
        filtered = filtered.loc[filtered["status"] == status].reset_index(drop=True).copy()

    analytics = build_energy_analytics_from_df(
        filtered,
        interval_hours=interval_hours,
    )

    if not analytics["has_data"]:
        return {
            "has_data": False,
            "data_source": EXPECTED_DATA_SOURCE,
            "interval_hours": analytics["interval_hours"],
            "rate_per_kwh": float(rate_per_kwh),
            "overview": {
                "total_records": 0,
                "total_energy_kwh": 0.0,
                "average_energy_per_record_kwh": 0.0,
                "total_estimated_cost_inr": 0.0,
            },
            "history_table": pd.DataFrame(columns=list(HISTORY_TABLE_COLUMNS)),
            "power_trend_df": pd.DataFrame(columns=list(TREND_TABLE_COLUMNS)),
            "appliance_summary_df": pd.DataFrame(
                columns=list(APPLIANCE_SUMMARY_COLUMNS)
            ),
        }

    duration = analytics["interval_hours"]
    working = filtered.copy()
    working["_sort_dt"] = working["timestamp"].map(_parse_sort_key)
    working = working.sort_values(["_sort_dt", "appliance_name"]).reset_index(drop=True)

    energy_values = working["power_w"].map(
        lambda power: calculate_energy_kwh(float(power), duration)
    )
    cost_values = energy_values.map(
        lambda kwh: calculate_electricity_cost(float(kwh), rate_per_kwh)
    )

    history_table = pd.DataFrame(
        {
            "Timestamp": working["timestamp"],
            "Appliance Name": working["appliance_name"],
            "Status": working["status"],
            "Power (W)": working["power_w"].round(2),
            "Rated Power (W)": working["rated_power_w"].round(2),
            "Estimated Energy (kWh)": energy_values,
            "Estimated Cost (₹)": cost_values,
            "Data Source": working["data_source"],
        },
        columns=list(HISTORY_TABLE_COLUMNS),
    )

    total_records = len(history_table)
    total_energy_kwh = round(
        float(history_table["Estimated Energy (kWh)"].sum()),
        ENERGY_PRECISION,
    )
    average_energy_per_record_kwh = round(
        total_energy_kwh / total_records,
        ENERGY_PRECISION,
    )
    total_estimated_cost_inr = round(
        float(history_table["Estimated Cost (₹)"].sum()),
        COST_PRECISION,
    )

    grouped_app = (
        history_table.groupby("Appliance Name", as_index=False)
        .agg(
            readings=("Power (W)", "count"),
            total_energy_kwh=("Estimated Energy (kWh)", "sum"),
            total_cost_inr=("Estimated Cost (₹)", "sum"),
        )
        .sort_values(
            by=["total_energy_kwh", "Appliance Name"],
            ascending=[False, True],
        )
        .reset_index(drop=True)
    )

    appliance_summary_df = pd.DataFrame(
        {
            "Appliance Name": grouped_app["Appliance Name"],
            "Readings": grouped_app["readings"].astype(int),
            "Total Estimated Energy (kWh)": grouped_app["total_energy_kwh"].round(
                ENERGY_PRECISION
            ),
            "Total Estimated Cost (₹)": grouped_app["total_cost_inr"].round(
                COST_PRECISION
            ),
        },
        columns=list(APPLIANCE_SUMMARY_COLUMNS),
    )

    return {
        "has_data": True,
        "data_source": EXPECTED_DATA_SOURCE,
        "interval_hours": duration,
        "rate_per_kwh": float(rate_per_kwh),
        "overview": {
            "total_records": total_records,
            "total_energy_kwh": total_energy_kwh,
            "average_energy_per_record_kwh": average_energy_per_record_kwh,
            "total_estimated_cost_inr": total_estimated_cost_inr,
        },
        "history_table": history_table,
        "power_trend_df": analytics["trend_df"],
        "appliance_summary_df": appliance_summary_df,
    }


def load_history_report(
    *,
    file_path: str | Path = DEFAULT_CSV_PATH,
    appliance_id: str | None = None,
    status: str = "All",
    start_time: str | datetime | None = None,
    end_time: str | datetime | None = None,
    interval_hours: float = DEFAULT_ANALYTICS_INTERVAL_HOURS,
    rate_per_kwh: float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Load stored CSV history (read-only) and build a filtered history report."""
    raw_df = load_readings(file_path=file_path)
    report = build_history_report_from_df(
        raw_df,
        appliance_id=appliance_id,
        status=status,
        start_time=start_time,
        end_time=end_time,
        interval_hours=interval_hours,
        rate_per_kwh=rate_per_kwh,
    )
    report["raw_record_count"] = len(raw_df)
    return report


def export_report_to_csv_string(history_table: pd.DataFrame) -> str:
    """Serialize a filtered history report DataFrame to an in-memory CSV string.

    Never writes files to disk or modifies ``data/energy_readings.csv``.
    """
    if not isinstance(history_table, pd.DataFrame):
        raise TypeError("history_table must be a Pandas DataFrame.")

    missing = [col for col in HISTORY_TABLE_COLUMNS if col not in history_table.columns]
    if missing:
        raise ValueError(
            f"history_table is missing required report columns: {', '.join(missing)}"
        )

    return history_table[list(HISTORY_TABLE_COLUMNS)].to_csv(index=False)

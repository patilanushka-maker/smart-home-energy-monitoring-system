"""Unit tests for the Electricity Cost page helper module."""

import pandas as pd
import pytest

from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_electricity_cost,
)
from home_energy.electricity_cost import (
    COST_BREAKDOWN_COLUMNS,
    DEFAULT_COST_DURATION_HOURS,
    build_historical_cost_data,
    build_snapshot_cost_data,
    build_snapshot_cost_from_readings,
)
from home_energy.energy import calculate_energy_kwh
from home_energy.simulator import get_default_appliance_profiles
from home_energy.storage import DEFAULT_CSV_PATH, save_readings


def _make_reading(
    appliance_id: str,
    appliance_name: str,
    rated_power_w: float,
    power_w: float,
    status: str,
    timestamp: str,
) -> dict:
    return {
        "timestamp": timestamp,
        "appliance_id": appliance_id,
        "appliance_name": appliance_name,
        "rated_power_w": rated_power_w,
        "power_w": power_w,
        "status": status,
        "data_source": "simulated",
    }


def test_household_and_appliance_cost_breakdown_uses_default_tariff():
    data = build_snapshot_cost_data(seed=42)
    df = data["breakdown_df"]

    assert data["data_source"] == "simulated"
    assert data["duration_hours"] == DEFAULT_COST_DURATION_HOURS == 1.0
    assert data["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH == 8.0
    assert data["appliance_count"] == 7
    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == list(COST_BREAKDOWN_COLUMNS)
    assert len(df) == 7

    total_cost = data["total_estimated_cost_inr"]
    assert total_cost == round(float(df["Estimated Cost (₹)"].sum()), 2)
    assert total_cost > 0.0

    for _, row in df.iterrows():
        expected_kwh = calculate_energy_kwh(row["Current Simulated Power (W)"], 1.0)
        expected_cost = calculate_electricity_cost(expected_kwh, DEFAULT_TARIFF_INR_PER_KWH)
        expected_share = round((expected_cost / total_cost) * 100.0, 2)

        assert row["Estimated Energy (kWh)"] == expected_kwh
        assert row["Estimated Cost (₹)"] == expected_cost
        assert row["Share of Total Cost (%)"] == expected_share
        assert 0.0 <= row["Share of Total Cost (%)"] <= 100.0


def test_highest_lowest_and_largest_share_appliances():
    readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1000.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 50.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("tv_01", "Television", 120.0, 0.0, "OFF", "2026-06-15T10:00:00+00:00"),
    ]
    data = build_snapshot_cost_from_readings(readings)
    summary = data["cost_summary"]

    assert summary["highest_cost_appliance"]["appliance_name"] == "Air Conditioner"
    assert summary["highest_cost_appliance"]["estimated_cost_inr"] == 8.0
    assert summary["lowest_cost_appliance"]["appliance_name"] == "Television"
    assert summary["lowest_cost_appliance"]["estimated_cost_inr"] == 0.0
    assert summary["largest_share_appliance"]["appliance_name"] == "Air Conditioner"
    assert summary["largest_share_appliance"]["cost_share_pct"] == round(
        (8.0 / 8.4) * 100.0, 2
    )


def test_zero_total_cost_handled_without_division_error():
    all_off = get_default_appliance_profiles()
    for profile in all_off:
        profile["status"] = "OFF"

    data = build_snapshot_cost_data(appliances=all_off, seed=42)
    df = data["breakdown_df"]

    assert data["total_energy_kwh"] == 0.0
    assert data["total_estimated_cost_inr"] == 0.0
    assert (df["Estimated Cost (₹)"] == 0.0).all()
    assert (df["Share of Total Cost (%)"] == 0.0).all()
    assert data["cost_summary"]["largest_share_appliance"] is None


def test_historical_cost_uses_one_hour_interval_and_default_tariff(tmp_path):
    csv_path = tmp_path / "hist_cost.csv"
    records = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1000.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 50.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1450.0, "ON", "2026-06-16T12:00:00+00:00"),
    ]
    save_readings(records, file_path=csv_path)

    hist = build_historical_cost_data(file_path=csv_path)
    assert hist["has_data"] is True
    assert hist["data_source"] == "simulated"
    assert hist["interval_hours"] == 1.0
    assert hist["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH == 8.0
    assert hist["record_count"] == 3
    assert hist["interval_count"] == 2
    # Total power = 1000 + 50 + 1450 = 2500 W -> 2.5 kWh at 1h -> ₹20.00 at ₹8/kWh
    assert hist["total_energy_kwh"] == 2.5
    assert hist["total_estimated_cost_inr"] == 20.0
    assert hist["period_start"] == "2026-06-15T10:00:00+00:00"
    assert hist["period_end"] == "2026-06-16T12:00:00+00:00"


def test_empty_historical_data_handled_safely(tmp_path):
    missing_path = tmp_path / "missing.csv"
    hist = build_historical_cost_data(file_path=missing_path)

    assert hist["has_data"] is False
    assert hist["total_energy_kwh"] == 0.0
    assert hist["total_estimated_cost_inr"] == 0.0
    assert hist["record_count"] == 0
    assert hist["period_start"] is None
    assert hist["period_end"] is None
    assert not missing_path.exists()


def test_invalid_inputs_rejected_safely():
    bad_readings = [
        {
            "timestamp": "2026-06-15T10:00:00+00:00",
            "appliance_id": "fan_01",
            "appliance_name": "Fan",
            "rated_power_w": 75.0,
            "power_w": 50.0,
            "status": "ON",
            "data_source": "utility_bill",
        }
    ]
    with pytest.raises(ValueError, match="Invalid readings"):
        build_snapshot_cost_from_readings(bad_readings)

    with pytest.raises(ValueError, match="rate_per_kwh"):
        build_snapshot_cost_data(seed=42, rate_per_kwh=-5.0)

    with pytest.raises(TypeError, match="rate_per_kwh"):
        build_historical_cost_data(rate_per_kwh=True)


def test_electricity_cost_never_writes_default_csv():
    assert not DEFAULT_CSV_PATH.exists()
    _ = build_snapshot_cost_data(seed=42)
    _ = build_historical_cost_data()
    assert not DEFAULT_CSV_PATH.exists()

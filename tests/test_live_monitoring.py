"""Unit tests for the Live Monitoring helper module."""

import pandas as pd
import pytest

from home_energy.live_monitoring import (
    LIVE_TABLE_COLUMNS,
    build_live_monitoring_data,
    build_live_monitoring_from_readings,
)
from home_energy.simulator import get_default_appliance_profiles
from home_energy.storage import DEFAULT_CSV_PATH


def test_all_seven_appliances_and_counts_are_consistent():
    data = build_live_monitoring_data(seed=42)
    summary = data["household_summary"]
    table = data["appliance_table"]

    assert data["data_source"] == "simulated"
    assert isinstance(table, pd.DataFrame)
    assert list(table.columns) == list(LIVE_TABLE_COLUMNS)
    assert summary["appliance_count"] == 7
    assert len(table) == 7
    assert summary["appliances_on"] + summary["appliances_off"] == 7
    assert summary["appliances_on"] == int((table["Status"] == "ON").sum())
    assert summary["appliances_off"] == int((table["Status"] == "OFF").sum())


def test_total_power_and_rated_capacity_match_appliance_sums():
    data = build_live_monitoring_data(seed=42)
    summary = data["household_summary"]
    table = data["appliance_table"]

    expected_current = round(float(table["Current Simulated Power (W)"].sum()), 2)
    expected_rated = round(float(table["Rated Power (W)"].sum()), 2)

    assert summary["total_current_power_w"] == expected_current
    assert summary["total_rated_power_w"] == expected_rated


def test_usage_and_load_share_percentages_within_bounds_and_off_is_zero():
    data = build_live_monitoring_data(seed=42)
    summary = data["household_summary"]
    table = data["appliance_table"]

    total_power = summary["total_current_power_w"]
    assert total_power > 0.0

    for _, row in table.iterrows():
        usage_pct = row["Rated Power Used (%)"]
        share_pct = row["Household Load Share (%)"]

        assert 0.0 <= usage_pct <= 100.0
        assert 0.0 <= share_pct <= 100.0

        if row["Status"] == "OFF":
            assert row["Current Simulated Power (W)"] == 0.0
            assert usage_pct == 0.0
            assert share_pct == 0.0
        else:
            expected_usage = round(
                (row["Current Simulated Power (W)"] / row["Rated Power (W)"]) * 100.0,
                2,
            )
            expected_share = round(
                (row["Current Simulated Power (W)"] / total_power) * 100.0,
                2,
            )
            assert usage_pct == expected_usage
            assert share_pct == expected_share


def test_zero_household_power_handled_without_division_error():
    all_off_profiles = get_default_appliance_profiles()
    for profile in all_off_profiles:
        profile["status"] = "OFF"

    data = build_live_monitoring_data(appliances=all_off_profiles, seed=42)
    summary = data["household_summary"]
    table = data["appliance_table"]

    assert summary["total_current_power_w"] == 0.0
    assert summary["appliances_on"] == 0
    assert summary["appliances_off"] == 7
    assert (table["Rated Power Used (%)"] == 0.0).all()
    assert (table["Household Load Share (%)"] == 0.0).all()


def test_invalid_readings_rejected_safely():
    bad_readings = [
        {
            "timestamp": "2026-06-15T12:00:00+00:00",
            "appliance_id": "fan_01",
            "appliance_name": "Fan",
            "rated_power_w": 75.0,
            "power_w": 50.0,
            "status": "ON",
            "data_source": "real_meter",
        }
    ]
    with pytest.raises(ValueError, match="Invalid readings for live monitoring"):
        build_live_monitoring_from_readings(bad_readings)


def test_refresh_generates_fresh_simulated_snapshot():
    snap_1 = build_live_monitoring_data(seed=10)
    snap_2 = build_live_monitoring_data(seed=20)

    assert snap_1["data_source"] == "simulated"
    assert snap_2["data_source"] == "simulated"
    assert (
        snap_1["household_summary"]["total_current_power_w"]
        != snap_2["household_summary"]["total_current_power_w"]
    )


def test_live_monitoring_does_not_write_csv():
    existed_before = DEFAULT_CSV_PATH.exists()
    _ = build_live_monitoring_data(seed=42)
    _ = build_live_monitoring_data(seed=99)

    assert DEFAULT_CSV_PATH.exists() == existed_before
    assert not DEFAULT_CSV_PATH.exists()

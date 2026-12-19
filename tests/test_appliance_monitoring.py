"""Unit tests for the Appliance Monitoring helper module."""

import pandas as pd
import pytest

from home_energy.appliance_monitoring import (
    COMPARISON_TABLE_COLUMNS,
    DEFAULT_APPLIANCE_DURATION_HOURS,
    build_appliance_monitoring_data,
    get_appliance_details,
)
from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_electricity_cost,
)
from home_energy.energy import calculate_energy_kwh
from home_energy.simulator import get_default_appliance_profiles
from home_energy.storage import DEFAULT_CSV_PATH

EXPECTED_APPLIANCE_NAMES = {
    "Fan",
    "Television",
    "Refrigerator",
    "Air Conditioner",
    "Washing Machine",
    "Lights",
    "Laptop",
}


def test_all_seven_appliances_available_and_table_columns():
    data = build_appliance_monitoring_data(seed=42)
    table = data["comparison_table"]

    assert data["data_source"] == "simulated"
    assert data["duration_hours"] == DEFAULT_APPLIANCE_DURATION_HOURS == 1.0
    assert data["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH == 8.0
    assert len(data["appliance_names"]) == 7
    assert set(data["appliance_names"]) == EXPECTED_APPLIANCE_NAMES
    assert isinstance(table, pd.DataFrame)
    assert len(table) == 7
    assert list(table.columns) == list(COMPARISON_TABLE_COLUMNS)


def test_appliance_selection_returns_correct_details_and_calculations():
    data = build_appliance_monitoring_data(seed=42)
    total_power = data["household_summary"]["total_current_power_w"]

    ac_details = get_appliance_details(data, "Air Conditioner")
    assert ac_details["appliance_name"] == "Air Conditioner"
    assert ac_details["status"] == "ON"
    assert ac_details["data_source"] == "simulated"
    assert ac_details["rated_power_w"] == 1500.0
    assert 0.0 < ac_details["power_w"] <= 1500.0
    assert ac_details["rated_usage_pct"] == round(
        (ac_details["power_w"] / 1500.0) * 100.0, 2
    )
    assert ac_details["energy_kwh"] == calculate_energy_kwh(ac_details["power_w"], 1.0)
    assert ac_details["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH
    assert ac_details["estimated_cost_inr"] == calculate_electricity_cost(
        ac_details["energy_kwh"], DEFAULT_TARIFF_INR_PER_KWH
    )
    assert ac_details["household_load_share_pct"] == round(
        (ac_details["power_w"] / total_power) * 100.0, 2
    )

    tv_details = get_appliance_details(data, "Television")
    assert tv_details["appliance_name"] == "Television"
    assert tv_details["status"] == "OFF"
    assert tv_details["power_w"] == 0.0
    assert tv_details["rated_usage_pct"] == 0.0
    assert tv_details["energy_kwh"] == 0.0
    assert tv_details["estimated_cost_inr"] == 0.0
    assert tv_details["household_load_share_pct"] == 0.0


def test_zero_household_power_handled_safely():
    all_off = get_default_appliance_profiles()
    for profile in all_off:
        profile["status"] = "OFF"

    data = build_appliance_monitoring_data(appliances=all_off, seed=42)
    assert data["household_summary"]["total_current_power_w"] == 0.0

    for name in data["appliance_names"]:
        details = get_appliance_details(data, name)
        assert details["status"] == "OFF"
        assert details["power_w"] == 0.0
        assert details["rated_usage_pct"] == 0.0
        assert details["household_load_share_pct"] == 0.0
        assert details["energy_kwh"] == 0.0
        assert details["estimated_cost_inr"] == 0.0


@pytest.mark.parametrize("bad_selection", ["", "   ", "NonExistentAppliance", None])
def test_invalid_appliance_selection_handled_safely(bad_selection):
    data = build_appliance_monitoring_data(seed=42)
    with pytest.raises(ValueError):
        get_appliance_details(data, bad_selection)


def test_invalid_monitoring_data_rejected():
    with pytest.raises(TypeError):
        get_appliance_details("not-a-dict", "Fan")


def test_refresh_generates_new_simulated_snapshot():
    snap_1 = build_appliance_monitoring_data(seed=10)
    snap_2 = build_appliance_monitoring_data(seed=20)

    assert (
        snap_1["household_summary"]["total_current_power_w"]
        != snap_2["household_summary"]["total_current_power_w"]
    )


def test_appliance_monitoring_does_not_write_csv():
    existed_before = DEFAULT_CSV_PATH.exists()
    _ = build_appliance_monitoring_data(seed=42)
    _ = build_appliance_monitoring_data(seed=99)

    assert DEFAULT_CSV_PATH.exists() == existed_before
    assert not DEFAULT_CSV_PATH.exists()

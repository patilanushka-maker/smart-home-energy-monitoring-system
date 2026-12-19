"""Unit tests for estimated electricity cost calculations (INR)."""

import copy
import math

import pytest

from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_appliance_cost,
    calculate_electricity_cost,
    calculate_household_cost,
)
from home_energy.energy import calculate_household_energy
from home_energy.simulator import generate_all_appliance_readings


@pytest.fixture
def valid_appliance_energy():
    return {
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "power_w": 1000.0,
        "duration_hours": 2.5,
        "energy_kwh": 2.5,
        "data_source": "simulated",
    }


@pytest.fixture
def valid_household_energy(valid_appliance_energy):
    fan_energy = {
        "appliance_id": "fan_01",
        "appliance_name": "Fan",
        "power_w": 50.0,
        "duration_hours": 2.5,
        "energy_kwh": 0.125,
        "data_source": "simulated",
    }
    tv_energy = {
        "appliance_id": "tv_01",
        "appliance_name": "Television",
        "power_w": 0.0,
        "duration_hours": 2.5,
        "energy_kwh": 0.0,
        "data_source": "simulated",
    }
    return {
        "appliance_count": 3,
        "duration_hours": 2.5,
        "total_energy_kwh": 2.625,
        "appliances": [valid_appliance_energy, fan_energy, tv_energy],
        "data_source": "simulated",
    }


def test_default_tariff_value():
    assert DEFAULT_TARIFF_INR_PER_KWH == 8.0
    assert calculate_electricity_cost(1.0) == 8.0


def test_basic_cost_formula():
    assert calculate_electricity_cost(1, 8) == 8.0
    assert calculate_electricity_cost(2.5, 8) == 20.0
    assert calculate_electricity_cost(1.234, 7.25) == 8.95


def test_zero_energy_and_zero_tariff():
    assert calculate_electricity_cost(0, 8.0) == 0.0
    assert calculate_electricity_cost(5.0, 0) == 0.0
    assert calculate_electricity_cost(0, 0) == 0.0


def test_negative_values_rejected():
    with pytest.raises(ValueError, match="energy_kwh"):
        calculate_electricity_cost(-1.0, 8.0)

    with pytest.raises(ValueError, match="rate_per_kwh"):
        calculate_electricity_cost(1.0, -8.0)


@pytest.mark.parametrize("bad_val", [True, False, "8", None])
def test_boolean_and_non_numeric_inputs_rejected(bad_val):
    with pytest.raises(TypeError, match="energy_kwh"):
        calculate_electricity_cost(bad_val, 8.0)

    with pytest.raises(TypeError, match="rate_per_kwh"):
        calculate_electricity_cost(1.0, bad_val)


@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf])
def test_nan_and_infinity_rejected(bad_val):
    with pytest.raises(ValueError, match="finite"):
        calculate_electricity_cost(bad_val, 8.0)

    with pytest.raises(ValueError, match="finite"):
        calculate_electricity_cost(1.0, bad_val)


def test_valid_appliance_cost(valid_appliance_energy):
    result = calculate_appliance_cost(valid_appliance_energy, rate_per_kwh=8.0)

    assert result == {
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "energy_kwh": 2.5,
        "rate_per_kwh": 8.0,
        "estimated_cost_inr": 20.0,
        "data_source": "simulated",
    }


@pytest.mark.parametrize(
    "invalid_input,expected_exc",
    [
        ("not-a-dict", TypeError),
        ({"appliance_id": "ac_01"}, ValueError),
        (
            {
                "appliance_id": "",
                "appliance_name": "AC",
                "energy_kwh": 1.0,
                "data_source": "simulated",
            },
            ValueError,
        ),
        (
            {
                "appliance_id": "ac_01",
                "appliance_name": "AC",
                "energy_kwh": -1.0,
                "data_source": "simulated",
            },
            ValueError,
        ),
        (
            {
                "appliance_id": "ac_01",
                "appliance_name": "AC",
                "energy_kwh": 1.0,
                "data_source": "utility_bill",
            },
            ValueError,
        ),
    ],
)
def test_invalid_appliance_energy_input_rejected(invalid_input, expected_exc):
    with pytest.raises(expected_exc):
        calculate_appliance_cost(invalid_input, rate_per_kwh=8.0)


def test_household_cost_summary_and_total_matches_sum(valid_household_energy):
    summary = calculate_household_cost(valid_household_energy, rate_per_kwh=8.0)

    assert summary["appliance_count"] == 3
    assert summary["rate_per_kwh"] == 8.0
    assert summary["data_source"] == "simulated"
    assert len(summary["appliances"]) == 3
    assert all(a["data_source"] == "simulated" for a in summary["appliances"])

    expected_total = round(
        sum(a["estimated_cost_inr"] for a in summary["appliances"]), 2
    )
    assert summary["total_estimated_cost_inr"] == expected_total
    assert summary["total_estimated_cost_inr"] == 21.0


def test_end_to_end_phase2_to_phase5_compatibility():
    readings = generate_all_appliance_readings(seed=42)
    hh_energy = calculate_household_energy(readings, duration_hours=2.0)
    hh_cost = calculate_household_cost(hh_energy, rate_per_kwh=DEFAULT_TARIFF_INR_PER_KWH)

    assert hh_cost["appliance_count"] == 7
    assert hh_cost["rate_per_kwh"] == 8.0
    assert hh_cost["data_source"] == "simulated"
    expected_total = round(
        sum(a["estimated_cost_inr"] for a in hh_cost["appliances"]), 2
    )
    assert hh_cost["total_estimated_cost_inr"] == expected_total
    assert hh_cost["total_estimated_cost_inr"] > 0.0


def test_empty_household_summary():
    empty_energy = calculate_household_energy([], duration_hours=1.0)
    summary = calculate_household_cost(empty_energy, rate_per_kwh=8.0)

    assert summary == {
        "appliance_count": 0,
        "rate_per_kwh": 8.0,
        "total_energy_kwh": 0.0,
        "total_estimated_cost_inr": 0.0,
        "appliances": [],
        "data_source": "simulated",
    }


def test_input_immutability(valid_appliance_energy, valid_household_energy):
    app_copy = copy.deepcopy(valid_appliance_energy)
    hh_copy = copy.deepcopy(valid_household_energy)

    _ = calculate_appliance_cost(valid_appliance_energy, rate_per_kwh=8.0)
    _ = calculate_household_cost(valid_household_energy, rate_per_kwh=8.0)

    assert valid_appliance_energy == app_copy
    assert valid_household_energy == hh_copy

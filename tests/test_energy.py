"""Unit tests for simulated electricity energy calculations (kWh)."""

import copy
import math

import pytest

from home_energy.energy import (
    calculate_appliance_energy,
    calculate_energy_kwh,
    calculate_household_energy,
)
from home_energy.simulator import generate_all_appliance_readings


@pytest.fixture
def valid_on_reading():
    return {
        "timestamp": "2026-06-15T10:30:00+00:00",
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "rated_power_w": 1500.0,
        "power_w": 1000.0,
        "status": "ON",
        "data_source": "simulated",
    }


@pytest.fixture
def valid_off_reading():
    return {
        "timestamp": "2026-06-15T10:30:00+00:00",
        "appliance_id": "tv_01",
        "appliance_name": "Television",
        "rated_power_w": 120.0,
        "power_w": 0.0,
        "status": "OFF",
        "data_source": "simulated",
    }


def test_basic_energy_formula():
    assert calculate_energy_kwh(1000, 1) == 1.0
    assert calculate_energy_kwh(500, 2) == 1.0
    assert calculate_energy_kwh(75, 0.5) == 0.0375
    assert calculate_energy_kwh(333.3333, 1.0) == 0.333333


def test_zero_power_and_zero_duration():
    assert calculate_energy_kwh(0, 5) == 0.0
    assert calculate_energy_kwh(1200, 0) == 0.0
    assert calculate_energy_kwh(0, 0) == 0.0


def test_negative_power_and_duration_rejected():
    with pytest.raises(ValueError, match="power_w"):
        calculate_energy_kwh(-100, 1)

    with pytest.raises(ValueError, match="duration_hours"):
        calculate_energy_kwh(100, -1)


@pytest.mark.parametrize("bad_val", [True, False, "100", None])
def test_boolean_and_non_numeric_inputs_rejected(bad_val):
    with pytest.raises(TypeError, match="power_w"):
        calculate_energy_kwh(bad_val, 1)

    with pytest.raises(TypeError, match="duration_hours"):
        calculate_energy_kwh(100, bad_val)


@pytest.mark.parametrize("bad_val", [math.nan, math.inf, -math.inf])
def test_nan_and_infinity_rejected(bad_val):
    with pytest.raises(ValueError, match="finite"):
        calculate_energy_kwh(bad_val, 1)

    with pytest.raises(ValueError, match="finite"):
        calculate_energy_kwh(100, bad_val)


def test_valid_appliance_reading_energy(valid_on_reading):
    result = calculate_appliance_energy(valid_on_reading, duration_hours=1.5)

    assert result == {
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "power_w": 1000.0,
        "duration_hours": 1.5,
        "energy_kwh": 1.5,
        "data_source": "simulated",
    }


def test_off_appliance_energy_equals_zero(valid_off_reading):
    result = calculate_appliance_energy(valid_off_reading, duration_hours=3.0)

    assert result["energy_kwh"] == 0.0
    assert result["power_w"] == 0.0
    assert result["data_source"] == "simulated"


def test_invalid_appliance_reading_rejected(valid_on_reading):
    broken = dict(valid_on_reading, data_source="hardware")
    with pytest.raises(ValueError, match="data_source"):
        calculate_appliance_energy(broken, duration_hours=1.0)


def test_household_energy_summary_and_total_matches_sum(
    valid_on_reading, valid_off_reading
):
    second_on = {
        "timestamp": "2026-06-15T10:30:00+00:00",
        "appliance_id": "fan_01",
        "appliance_name": "Fan",
        "rated_power_w": 75.0,
        "power_w": 50.0,
        "status": "ON",
        "data_source": "simulated",
    }
    readings = [valid_on_reading, valid_off_reading, second_on]

    summary = calculate_household_energy(readings, duration_hours=2.0)

    assert summary["appliance_count"] == 3
    assert summary["duration_hours"] == 2.0
    assert summary["data_source"] == "simulated"
    assert len(summary["appliances"]) == 3
    assert all(a["data_source"] == "simulated" for a in summary["appliances"])

    expected_total = round(
        sum(a["energy_kwh"] for a in summary["appliances"]), 6
    )
    assert summary["total_energy_kwh"] == expected_total
    assert summary["total_energy_kwh"] == 2.1


def test_household_energy_with_phase2_simulator_readings():
    sim_readings = generate_all_appliance_readings(seed=42)
    summary = calculate_household_energy(sim_readings, duration_hours=1.0)

    assert summary["appliance_count"] == 7
    assert summary["data_source"] == "simulated"
    expected_total = round(
        sum(a["energy_kwh"] for a in summary["appliances"]), 6
    )
    assert summary["total_energy_kwh"] == expected_total
    assert summary["total_energy_kwh"] > 0.0


def test_empty_household_input():
    summary = calculate_household_energy([], duration_hours=2.0)

    assert summary == {
        "appliance_count": 0,
        "duration_hours": 2.0,
        "total_energy_kwh": 0.0,
        "appliances": [],
        "data_source": "simulated",
    }


def test_invalid_household_readings_rejected(valid_on_reading):
    bad_reading = dict(valid_on_reading, status="ON", power_w=0.0)
    with pytest.raises(ValueError, match="index 0"):
        calculate_household_energy([bad_reading], duration_hours=1.0)


def test_input_immutability(valid_on_reading, valid_off_reading):
    batch = [valid_on_reading, valid_off_reading]
    snapshot = copy.deepcopy(batch)

    _ = calculate_appliance_energy(valid_on_reading, duration_hours=1.0)
    _ = calculate_household_energy(batch, duration_hours=2.0)

    assert batch == snapshot

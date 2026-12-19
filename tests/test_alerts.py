"""Unit tests for simulated household energy alert generation."""

import copy
from datetime import datetime
import math

import pytest

from home_energy.alerts import (
    ALERT_TYPE_APPLIANCE_HIGH_POWER,
    ALERT_TYPE_APPLIANCE_POWER_SPIKE,
    ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
    SEVERITY_INFO,
    SEVERITY_WARNING,
    check_appliance_high_power,
    check_household_high_power,
    check_power_spikes,
    evaluate_alerts,
)
from home_energy.simulator import generate_all_appliance_readings

REQUIRED_ALERT_FIELDS = {
    "alert_id",
    "alert_type",
    "severity",
    "message",
    "timestamp",
    "appliance_id",
    "appliance_name",
    "current_power_w",
    "threshold",
    "data_source",
}


def _make_reading(
    appliance_id: str,
    appliance_name: str,
    rated_power_w: float,
    power_w: float,
    status: str = "ON",
    timestamp: str = "2026-06-15T12:00:00+00:00",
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


def test_default_threshold_constants():
    assert DEFAULT_HOUSEHOLD_HIGH_POWER_W == 2000.0
    assert DEFAULT_APPLIANCE_HIGH_POWER_W == 1200.0
    assert DEFAULT_POWER_SPIKE_PERCENT == 50.0


def test_no_alerts_below_thresholds():
    readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 900.0),
        _make_reading("fridge_01", "Refrigerator", 150.0, 100.0),
    ]
    assert check_household_high_power(readings) == []
    assert check_appliance_high_power(readings) == []
    assert evaluate_alerts(readings) == []


def test_household_high_power_alert_and_fields():
    readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1400.0),
        _make_reading("washer_01", "Washing Machine", 700.0, 650.0),
    ]
    alerts = check_household_high_power(readings, threshold_w=2000.0)

    assert len(alerts) == 1
    alert = alerts[0]
    assert set(alert.keys()) == REQUIRED_ALERT_FIELDS
    assert alert["alert_type"] == ALERT_TYPE_HOUSEHOLD_HIGH_POWER
    assert alert["severity"] == SEVERITY_WARNING
    assert alert["appliance_id"] is None
    assert alert["appliance_name"] is None
    assert alert["current_power_w"] == 2050.0
    assert alert["threshold"] == 2000.0
    assert alert["data_source"] == "simulated"
    assert "simulated" in alert["message"].lower()

    parsed_ts = datetime.fromisoformat(alert["timestamp"])
    assert parsed_ts.tzinfo is not None and parsed_ts.utcoffset() is not None


def test_household_power_exactly_at_threshold_produces_no_alert():
    readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1500.0),
        _make_reading("washer_01", "Washing Machine", 500.0, 500.0),
    ]
    assert check_household_high_power(readings, threshold_w=2000.0) == []


def test_individual_appliance_high_power_alert():
    readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1350.0),
        _make_reading("fan_01", "Fan", 75.0, 50.0),
    ]
    alerts = check_appliance_high_power(readings, threshold_w=1200.0)

    assert len(alerts) == 1
    alert = alerts[0]
    assert set(alert.keys()) == REQUIRED_ALERT_FIELDS
    assert alert["alert_type"] == ALERT_TYPE_APPLIANCE_HIGH_POWER
    assert alert["severity"] == SEVERITY_WARNING
    assert alert["appliance_id"] == "ac_01"
    assert alert["appliance_name"] == "Air Conditioner"
    assert alert["current_power_w"] == 1350.0
    assert alert["threshold"] == 1200.0
    assert alert["data_source"] == "simulated"


def test_individual_power_exactly_at_threshold_produces_no_alert():
    readings = [_make_reading("ac_01", "Air Conditioner", 1500.0, 1200.0)]
    assert check_appliance_high_power(readings, threshold_w=1200.0) == []


def test_power_spike_detection():
    previous = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 600.0),
        _make_reading("fan_01", "Fan", 75.0, 40.0),
    ]
    current = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1000.0),  # +66.7% > 50%
        _make_reading("fan_01", "Fan", 75.0, 60.0),  # +50.0% == 50% (no alert)
    ]

    alerts = check_power_spikes(current, previous, spike_percent=50.0)
    assert len(alerts) == 1
    alert = alerts[0]
    assert set(alert.keys()) == REQUIRED_ALERT_FIELDS
    assert alert["alert_type"] == ALERT_TYPE_APPLIANCE_POWER_SPIKE
    assert alert["severity"] == SEVERITY_INFO
    assert alert["appliance_id"] == "ac_01"
    assert alert["appliance_name"] == "Air Conditioner"
    assert alert["current_power_w"] == 1000.0
    assert alert["threshold"] == 50.0
    assert alert["data_source"] == "simulated"
    assert "simulated power increase" in alert["message"].lower()


def test_power_spike_ignores_unmatched_and_zero_previous_power():
    previous = [
        _make_reading("tv_01", "Television", 120.0, 0.0, status="OFF"),
    ]
    current = [
        _make_reading("tv_01", "Television", 120.0, 100.0, status="ON"),
        _make_reading("laptop_01", "Laptop", 65.0, 60.0, status="ON"),
    ]

    alerts = check_power_spikes(current, previous, spike_percent=50.0)
    assert alerts == []


def test_invalid_current_and_previous_readings_rejected():
    valid = [_make_reading("fan_01", "Fan", 75.0, 50.0)]
    invalid = [dict(valid[0], data_source="hardware")]

    with pytest.raises(ValueError, match="Invalid readings"):
        check_household_high_power(invalid)

    with pytest.raises(ValueError, match="Invalid readings"):
        check_appliance_high_power(invalid)

    with pytest.raises(ValueError, match="Invalid current_readings"):
        check_power_spikes(invalid, valid)

    with pytest.raises(ValueError, match="Invalid previous_readings"):
        check_power_spikes(valid, invalid)

    with pytest.raises(ValueError, match="Invalid previous_readings"):
        evaluate_alerts(valid, previous_readings=invalid)


@pytest.mark.parametrize(
    "bad_threshold,expected_exc",
    [
        (0, ValueError),
        (-100, ValueError),
        (math.nan, ValueError),
        (math.inf, ValueError),
        (-math.inf, ValueError),
        (True, TypeError),
        (False, TypeError),
        ("2000", TypeError),
        (None, TypeError),
    ],
)
def test_invalid_thresholds_rejected(bad_threshold, expected_exc):
    readings = [_make_reading("fan_01", "Fan", 75.0, 50.0)]

    with pytest.raises(expected_exc):
        check_household_high_power(readings, threshold_w=bad_threshold)

    with pytest.raises(expected_exc):
        check_appliance_high_power(readings, threshold_w=bad_threshold)

    with pytest.raises(expected_exc):
        check_power_spikes(readings, readings, spike_percent=bad_threshold)

    with pytest.raises(expected_exc):
        evaluate_alerts(readings, household_threshold_w=bad_threshold)


def test_empty_readings_return_empty_list():
    assert check_household_high_power([]) == []
    assert check_appliance_high_power([]) == []
    assert check_power_spikes([], []) == []
    assert evaluate_alerts([]) == []
    assert evaluate_alerts([], previous_readings=[]) == []


def test_combined_alert_evaluation_with_multiple_conditions():
    previous = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 700.0),
        _make_reading("washer_01", "Washing Machine", 800.0, 700.0),
    ]
    current = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1400.0),  # high + spike
        _make_reading("washer_01", "Washing Machine", 800.0, 750.0),  # total = 2150 > 2000
    ]

    alerts = evaluate_alerts(
        current,
        previous_readings=previous,
        household_threshold_w=2000.0,
        appliance_threshold_w=1200.0,
        spike_percent=50.0,
    )

    alert_types = {alert["alert_type"] for alert in alerts}
    assert alert_types == {
        ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
        ALERT_TYPE_APPLIANCE_HIGH_POWER,
        ALERT_TYPE_APPLIANCE_POWER_SPIKE,
    }
    assert len(alerts) == 3

    alert_ids = [alert["alert_id"] for alert in alerts]
    assert len(set(alert_ids)) == len(alert_ids)
    assert all(alert["data_source"] == "simulated" for alert in alerts)


def test_no_duplicate_alerts_for_same_condition_and_appliance():
    duplicated_readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1400.0),
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1450.0),
    ]
    previous = [_make_reading("ac_01", "Air Conditioner", 1500.0, 700.0)]

    alerts = evaluate_alerts(duplicated_readings, previous_readings=previous)
    keys = [(a["alert_type"], a["appliance_id"]) for a in alerts]
    assert len(keys) == len(set(keys))


def test_input_immutability():
    previous = generate_all_appliance_readings(seed=10)
    current = generate_all_appliance_readings(seed=20)
    prev_copy = copy.deepcopy(previous)
    curr_copy = copy.deepcopy(current)

    _ = evaluate_alerts(
        current,
        previous_readings=previous,
        household_threshold_w=500.0,
        appliance_threshold_w=400.0,
        spike_percent=10.0,
    )

    assert previous == prev_copy
    assert current == curr_copy

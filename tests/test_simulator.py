"""Unit tests for the simulated household energy module."""

from datetime import datetime, timezone
import pytest

from home_energy.simulator import (
    DATA_SOURCE,
    generate_all_appliance_readings,
    generate_appliance_reading,
    generate_household_snapshot,
    get_default_appliance_profiles,
    validate_appliance_profile,
)

EXPECTED_APPLIANCE_NAMES = {
    "Fan",
    "Television",
    "Refrigerator",
    "Air Conditioner",
    "Washing Machine",
    "Lights",
    "Laptop",
}

REQUIRED_READING_FIELDS = {
    "timestamp",
    "appliance_id",
    "appliance_name",
    "rated_power_w",
    "power_w",
    "status",
    "data_source",
}


def test_default_appliance_profiles_and_count():
    profiles = get_default_appliance_profiles()
    assert len(profiles) == 7

    names = {profile["appliance_name"] for profile in profiles}
    assert names == EXPECTED_APPLIANCE_NAMES

    for profile in profiles:
        validate_appliance_profile(profile)
        assert "power_w" in profile
        assert isinstance(profile["rated_power_w"], float)
        assert profile["rated_power_w"] > 0


def test_default_appliance_profiles_returns_fresh_copies():
    first = get_default_appliance_profiles()
    first[0]["status"] = "OFF"
    first[0]["rated_power_w"] = 9999.0

    second = get_default_appliance_profiles()
    assert second[0]["rated_power_w"] != 9999.0


def test_reading_contains_required_fields_and_simulated_source():
    profile = get_default_appliance_profiles()[0]
    reading = generate_appliance_reading(profile, seed=42)

    assert set(reading.keys()) == REQUIRED_READING_FIELDS
    assert reading["data_source"] == "simulated"
    assert reading["data_source"] == DATA_SOURCE
    assert isinstance(reading["rated_power_w"], float)
    assert isinstance(reading["power_w"], float)


def test_reading_timestamp_is_valid_and_timezone_aware():
    reading = generate_appliance_reading(get_default_appliance_profiles()[0], seed=1)
    parsed = datetime.fromisoformat(reading["timestamp"])

    assert parsed.tzinfo is not None
    assert parsed.utcoffset() is not None


def test_naive_timestamp_is_rejected():
    profile = get_default_appliance_profiles()[0]
    naive_ts = datetime(2026, 1, 1, 12, 0, 0)

    with pytest.raises(ValueError, match="timezone-aware"):
        generate_appliance_reading(profile, seed=1, timestamp=naive_ts)


def test_power_is_non_negative_and_never_exceeds_rated_power():
    for seed in range(25):
        readings = generate_all_appliance_readings(seed=seed)
        assert len(readings) == 7
        for reading in readings:
            assert reading["power_w"] >= 0.0
            assert reading["power_w"] <= reading["rated_power_w"]
            assert reading["data_source"] == "simulated"


def test_off_appliance_always_produces_zero_power():
    off_appliance = {
        "appliance_id": "tv_01",
        "appliance_name": "Television",
        "rated_power_w": 120.0,
        "status": "OFF",
        "power_w": 0.0,
    }
    for seed in range(15):
        reading = generate_appliance_reading(off_appliance, seed=seed)
        assert reading["status"] == "OFF"
        assert reading["power_w"] == 0.0


def test_on_appliance_produces_valid_and_varying_readings():
    on_appliance = {
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "rated_power_w": 1500.0,
        "status": "ON",
        "power_w": 0.0,
    }
    observed_values = set()
    for seed in range(10):
        reading = generate_appliance_reading(on_appliance, seed=seed)
        assert reading["status"] == "ON"
        assert 0.0 < reading["power_w"] <= 1500.0
        observed_values.add(reading["power_w"])

    assert len(observed_values) > 1


def test_reproducibility_with_fixed_seed():
    fixed_time = datetime(2026, 6, 15, 10, 30, 0, tzinfo=timezone.utc)

    snapshot_a = generate_household_snapshot(seed=123, timestamp=fixed_time)
    snapshot_b = generate_household_snapshot(seed=123, timestamp=fixed_time)

    assert snapshot_a == snapshot_b


def test_household_summary_correctness():
    fixed_time = datetime(2026, 6, 15, 10, 30, 0, tzinfo=timezone.utc)
    snapshot = generate_household_snapshot(seed=7, timestamp=fixed_time)

    readings = snapshot["readings"]
    summary = snapshot["summary"]

    assert snapshot["data_source"] == "simulated"
    assert snapshot["timestamp"] == fixed_time.isoformat()
    assert len(readings) == 7
    assert all(r["data_source"] == "simulated" for r in readings)

    expected_rated = round(sum(r["rated_power_w"] for r in readings), 2)
    expected_current = round(sum(r["power_w"] for r in readings), 2)
    expected_on = sum(1 for r in readings if r["status"] == "ON")
    expected_off = sum(1 for r in readings if r["status"] == "OFF")

    assert summary["total_rated_power_w"] == expected_rated
    assert summary["total_current_power_w"] == expected_current
    assert summary["appliance_count"] == 7
    assert summary["appliances_on"] == expected_on
    assert summary["appliances_off"] == expected_off
    assert summary["appliances_on"] + summary["appliances_off"] == 7


@pytest.mark.parametrize(
    "invalid_profile,expected_exception",
    [
        ("not-a-dict", TypeError),
        ({"appliance_id": "x"}, ValueError),
        (
            {
                "appliance_id": "",
                "appliance_name": "Fan",
                "rated_power_w": 75.0,
                "status": "ON",
            },
            ValueError,
        ),
        (
            {
                "appliance_id": "fan_01",
                "appliance_name": "Fan",
                "rated_power_w": -10.0,
                "status": "ON",
            },
            ValueError,
        ),
        (
            {
                "appliance_id": "fan_01",
                "appliance_name": "Fan",
                "rated_power_w": 75.0,
                "status": "STANDBY",
            },
            ValueError,
        ),
    ],
)
def test_validate_appliance_profile_rejects_invalid_inputs(
    invalid_profile, expected_exception
):
    with pytest.raises(expected_exception):
        validate_appliance_profile(invalid_profile)

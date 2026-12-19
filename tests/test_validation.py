"""Unit tests for the simulated energy reading validation layer."""

import copy
import math

import pandas as pd
import pytest

from home_energy.simulator import (
    generate_all_appliance_readings,
    generate_household_snapshot,
)
from home_energy.validation import (
    REQUIRED_READING_FIELDS,
    readings_to_dataframe,
    validate_reading,
    validate_readings,
)


@pytest.fixture
def valid_on_reading():
    return {
        "timestamp": "2026-06-15T10:30:00+00:00",
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "rated_power_w": 1500.0,
        "power_w": 925.5,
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


def test_valid_single_reading_on_and_off(valid_on_reading, valid_off_reading):
    validate_reading(valid_on_reading)
    validate_reading(valid_off_reading)


def test_valid_batch_and_simulator_readings(valid_on_reading, valid_off_reading):
    result = validate_readings([valid_on_reading, valid_off_reading])
    assert result["is_valid"] is True
    assert result["total_count"] == 2
    assert result["valid_count"] == 2
    assert result["invalid_count"] == 0
    assert result["errors"] == []

    # Verify Phase 2 simulator outputs pass Phase 3 validation
    sim_readings = generate_all_appliance_readings(seed=42)
    sim_result = validate_readings(sim_readings)
    assert sim_result["is_valid"] is True
    assert sim_result["valid_count"] == 7

    snapshot = generate_household_snapshot(seed=99)
    assert validate_readings(snapshot["readings"])["is_valid"] is True


def test_missing_required_fields(valid_on_reading):
    for field in REQUIRED_READING_FIELDS:
        broken = dict(valid_on_reading)
        del broken[field]
        with pytest.raises(ValueError, match="Missing required reading fields"):
            validate_reading(broken)


@pytest.mark.parametrize("field", ["appliance_id", "appliance_name"])
@pytest.mark.parametrize("bad_value", ["", "   ", None, 123])
def test_empty_or_invalid_appliance_id_and_name(valid_on_reading, field, bad_value):
    broken = dict(valid_on_reading)
    broken[field] = bad_value
    with pytest.raises(ValueError, match=field):
        validate_reading(broken)


@pytest.mark.parametrize("bad_ts", ["not-a-timestamp", "", "2026-13-45", None, 12345])
def test_invalid_timestamp(valid_on_reading, bad_ts):
    broken = dict(valid_on_reading)
    broken["timestamp"] = bad_ts
    with pytest.raises(ValueError, match="timestamp"):
        validate_reading(broken)


def test_naive_timestamp_without_timezone(valid_on_reading):
    broken = dict(valid_on_reading)
    broken["timestamp"] = "2026-06-15T10:30:00"
    with pytest.raises(ValueError, match="timezone"):
        validate_reading(broken)


def test_negative_and_zero_rated_power(valid_on_reading):
    negative = dict(valid_on_reading, rated_power_w=-100.0)
    with pytest.raises(ValueError, match="rated_power_w"):
        validate_reading(negative)

    zero = dict(valid_on_reading, rated_power_w=0.0)
    with pytest.raises(ValueError, match="rated_power_w"):
        validate_reading(zero)


def test_non_finite_power_values_rejected(valid_on_reading):
    for bad_val in (math.nan, math.inf, -math.inf):
        with pytest.raises(TypeError, match="rated_power_w"):
            validate_reading(dict(valid_on_reading, rated_power_w=bad_val))
        with pytest.raises(TypeError, match="power_w"):
            validate_reading(dict(valid_on_reading, power_w=bad_val))


def test_negative_current_power(valid_on_reading):
    broken = dict(valid_on_reading, power_w=-5.0)
    with pytest.raises(ValueError, match="non-negative"):
        validate_reading(broken)


def test_current_power_exceeding_rated_power(valid_on_reading):
    broken = dict(valid_on_reading, power_w=1500.01)
    with pytest.raises(ValueError, match="cannot exceed rated_power_w"):
        validate_reading(broken)


@pytest.mark.parametrize("bool_val", [True, False])
def test_boolean_values_rejected_in_numeric_fields(valid_on_reading, bool_val):
    with pytest.raises(TypeError, match="rated_power_w"):
        validate_reading(dict(valid_on_reading, rated_power_w=bool_val))

    with pytest.raises(TypeError, match="power_w"):
        validate_reading(dict(valid_on_reading, power_w=bool_val))


@pytest.mark.parametrize("bad_status", ["on", "off", "STANDBY", "", None, 1])
def test_invalid_status(valid_on_reading, bad_status):
    broken = dict(valid_on_reading, status=bad_status)
    with pytest.raises(ValueError, match="status"):
        validate_reading(broken)


def test_off_appliance_with_nonzero_power(valid_off_reading):
    broken = dict(valid_off_reading, power_w=10.0)
    with pytest.raises(ValueError, match="OFF appliance"):
        validate_reading(broken)


def test_on_appliance_with_zero_power(valid_on_reading):
    broken = dict(valid_on_reading, power_w=0.0)
    with pytest.raises(ValueError, match="ON appliance"):
        validate_reading(broken)


@pytest.mark.parametrize("bad_source", ["real", "sensor", "SIMULATED", "", None])
def test_incorrect_data_source(valid_on_reading, bad_source):
    broken = dict(valid_on_reading, data_source=bad_source)
    with pytest.raises(ValueError, match="data_source"):
        validate_reading(broken)


def test_empty_batch():
    result = validate_readings([])
    assert result == {
        "is_valid": True,
        "total_count": 0,
        "valid_count": 0,
        "invalid_count": 0,
        "errors": [],
    }


def test_batch_with_multiple_invalid_records(valid_on_reading, valid_off_reading):
    bad_first = dict(valid_on_reading, data_source="hardware")
    bad_third = dict(valid_off_reading, power_w=25.0)
    batch = [bad_first, valid_on_reading, bad_third, valid_off_reading]

    result = validate_readings(batch)
    assert result["is_valid"] is False
    assert result["total_count"] == 4
    assert result["valid_count"] == 2
    assert result["invalid_count"] == 2
    assert len(result["errors"]) == 2
    assert result["errors"][0]["index"] == 0
    assert "data_source" in result["errors"][0]["reason"]
    assert result["errors"][1]["index"] == 2
    assert "OFF appliance" in result["errors"][1]["reason"]


def test_original_input_remains_unchanged(valid_on_reading, valid_off_reading):
    batch = [valid_on_reading, valid_off_reading]
    original_copy = copy.deepcopy(batch)

    validate_reading(valid_on_reading)
    validate_readings(batch)
    _ = readings_to_dataframe(batch)

    assert batch == original_copy


def test_valid_dataframe_conversion(valid_on_reading, valid_off_reading):
    df = readings_to_dataframe([valid_on_reading, valid_off_reading])

    assert isinstance(df, pd.DataFrame)
    assert len(df) == 2
    assert list(df.columns) == list(REQUIRED_READING_FIELDS)
    assert pd.api.types.is_numeric_dtype(df["rated_power_w"])
    assert pd.api.types.is_numeric_dtype(df["power_w"])
    assert df.loc[0, "power_w"] == 925.5
    assert df.loc[1, "power_w"] == 0.0
    assert list(df["data_source"]) == ["simulated", "simulated"]


def test_empty_dataframe_conversion_and_column_consistency():
    df = readings_to_dataframe([])

    assert isinstance(df, pd.DataFrame)
    assert df.empty
    assert list(df.columns) == list(REQUIRED_READING_FIELDS)


def test_dataframe_conversion_rejects_invalid_readings(valid_on_reading):
    bad_reading = dict(valid_on_reading, status="ON", power_w=0.0)
    with pytest.raises(ValueError, match="index 0"):
        readings_to_dataframe([bad_reading])

"""Unit tests for CSV storage, loading, and history filtering."""

import copy
import csv
from datetime import datetime, timezone
import importlib

import pandas as pd
import pytest

from home_energy.simulator import generate_all_appliance_readings
import home_energy.storage as storage_module
from home_energy.storage import (
    CSV_COLUMNS,
    DEFAULT_CSV_PATH,
    filter_readings,
    load_readings,
    save_reading,
    save_readings,
)


def _make_reading(
    appliance_id: str,
    appliance_name: str,
    rated_power_w: float,
    power_w: float,
    status: str = "ON",
    timestamp: str = "2026-06-15T10:00:00+00:00",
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


def test_no_automatic_write_during_import():
    importlib.reload(storage_module)
    assert not DEFAULT_CSV_PATH.exists()


def test_save_single_reading_and_header_order(tmp_path):
    csv_path = tmp_path / "single.csv"
    reading = _make_reading("ac_01", "Air Conditioner", 1500.0, 950.5)

    written = save_reading(reading, file_path=csv_path)
    assert written == 1
    assert csv_path.exists()

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        rows = list(csv.reader(f))

    assert rows[0] == list(CSV_COLUMNS)
    assert len(rows) == 2
    assert rows[1][1] == "ac_01"
    assert rows[1][6] == "simulated"


def test_save_multiple_readings_and_custom_str_path(tmp_path):
    csv_path = str(tmp_path / "batch.csv")
    readings = generate_all_appliance_readings(
        seed=42,
        timestamp=datetime(2026, 6, 15, 10, 0, tzinfo=timezone.utc),
    )

    written = save_readings(readings, file_path=csv_path)
    assert written == 7

    df = load_readings(file_path=csv_path)
    assert len(df) == 7
    assert list(df.columns) == list(CSV_COLUMNS)


def test_append_without_overwriting(tmp_path):
    csv_path = tmp_path / "history.csv"
    batch_1 = [_make_reading("fan_01", "Fan", 75.0, 50.0, timestamp="2026-06-15T10:00:00+00:00")]
    batch_2 = [_make_reading("tv_01", "Television", 120.0, 0.0, status="OFF", timestamp="2026-06-15T11:00:00+00:00")]

    assert save_readings(batch_1, file_path=csv_path) == 1
    assert save_readings(batch_2, file_path=csv_path) == 1

    with csv_path.open("r", encoding="utf-8", newline="") as f:
        lines = list(csv.reader(f))

    # 1 header + 2 data rows (header not duplicated)
    assert len(lines) == 3
    assert lines[0] == list(CSV_COLUMNS)

    df = load_readings(file_path=csv_path)
    assert list(df["appliance_id"]) == ["fan_01", "tv_01"]


def test_creates_missing_parent_directory(tmp_path):
    nested_path = tmp_path / "nested" / "sub" / "readings.csv"
    reading = _make_reading("lights_01", "Lights", 60.0, 45.0)

    assert not nested_path.parent.exists()
    assert save_readings([reading], file_path=nested_path) == 1
    assert nested_path.exists()


def test_empty_batch_does_not_create_file(tmp_path):
    csv_path = tmp_path / "missing_dir" / "empty.csv"

    written = save_readings([], file_path=csv_path)
    assert written == 0
    assert not csv_path.exists()
    assert not csv_path.parent.exists()


def test_invalid_batch_rejected_before_any_write(tmp_path):
    csv_path = tmp_path / "strict.csv"
    valid = _make_reading("fan_01", "Fan", 75.0, 50.0)
    invalid = dict(valid, data_source="hardware")

    with pytest.raises(ValueError, match="index 1"):
        save_readings([valid, invalid], file_path=csv_path)

    assert not csv_path.exists()

    # Also prove no partial append to an existing file
    assert save_readings([valid], file_path=csv_path) == 1
    with pytest.raises(ValueError, match="index 1"):
        save_readings([valid, invalid], file_path=csv_path)

    df = load_readings(file_path=csv_path)
    assert len(df) == 1


def test_save_does_not_mutate_input_records(tmp_path):
    csv_path = tmp_path / "immutable.csv"
    readings = generate_all_appliance_readings(seed=7)
    original = copy.deepcopy(readings)

    save_readings(readings, file_path=csv_path)
    assert readings == original


def test_load_missing_and_empty_csv_files(tmp_path):
    missing_df = load_readings(file_path=tmp_path / "does_not_exist.csv")
    assert isinstance(missing_df, pd.DataFrame)
    assert missing_df.empty
    assert list(missing_df.columns) == list(CSV_COLUMNS)

    zero_byte = tmp_path / "zero.csv"
    zero_byte.write_text("", encoding="utf-8")
    zero_df = load_readings(file_path=zero_byte)
    assert zero_df.empty
    assert list(zero_df.columns) == list(CSV_COLUMNS)

    header_only = tmp_path / "header_only.csv"
    header_only.write_text(",".join(CSV_COLUMNS) + "\n", encoding="utf-8")
    header_df = load_readings(file_path=header_only)
    assert header_df.empty
    assert list(header_df.columns) == list(CSV_COLUMNS)


def test_load_preserves_numeric_power_and_tz_aware_timestamps(tmp_path):
    csv_path = tmp_path / "typed.csv"
    readings = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1125.75, timestamp="2026-06-15T10:00:00+00:00"),
        _make_reading("tv_01", "Television", 120.0, 0.0, status="OFF", timestamp="2026-06-15T11:30:00+05:30"),
    ]
    save_readings(readings, file_path=csv_path)

    df = load_readings(file_path=csv_path)
    assert pd.api.types.is_numeric_dtype(df["rated_power_w"])
    assert pd.api.types.is_numeric_dtype(df["power_w"])
    assert df.loc[0, "power_w"] == 1125.75
    assert df.loc[1, "power_w"] == 0.0

    for ts in df["timestamp"]:
        parsed = datetime.fromisoformat(ts)
        assert parsed.tzinfo is not None and parsed.utcoffset() is not None


@pytest.mark.parametrize(
    "csv_content,error_match",
    [
        ("wrong,header\n1,2\n", "Malformed CSV header"),
        (
            ",".join(CSV_COLUMNS) + "\n2026-06-15T10:00:00+00:00,fan_01,Fan,75.0\n",
            "Malformed CSV row",
        ),
        (
            ",".join(CSV_COLUMNS) + "\n2026-06-15T10:00:00+00:00,fan_01,Fan,not_a_num,50.0,ON,simulated\n",
            "Invalid numeric power value",
        ),
        (
            ",".join(CSV_COLUMNS) + "\n2026-06-15T10:00:00+00:00,tv_01,Television,120.0,25.0,OFF,simulated\n",
            "OFF appliance",
        ),
        (
            ",".join(CSV_COLUMNS) + "\n2026-06-15T10:00:00+00:00,fan_01,Fan,75.0,50.0,ON,real_meter\n",
            "data_source",
        ),
    ],
)
def test_corrupted_or_invalid_csv_raises_error(tmp_path, csv_content, error_match):
    bad_csv = tmp_path / "corrupted.csv"
    bad_csv.write_text(csv_content, encoding="utf-8")

    with pytest.raises(ValueError, match=error_match):
        load_readings(file_path=bad_csv)


@pytest.fixture
def sample_history_df(tmp_path):
    csv_path = tmp_path / "filter_data.csv"
    readings = [
        _make_reading("fan_01", "Fan", 75.0, 40.0, timestamp="2026-06-15T08:00:00+00:00"),
        _make_reading("ac_01", "Air Conditioner", 1500.0, 900.0, timestamp="2026-06-15T10:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 55.0, timestamp="2026-06-15T12:00:00+00:00"),
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1100.0, timestamp="2026-06-15T14:00:00+00:00"),
    ]
    save_readings(readings, file_path=csv_path)
    return load_readings(file_path=csv_path)


def test_filter_by_appliance_id(sample_history_df):
    original = sample_history_df.copy(deep=True)
    filtered = filter_readings(sample_history_df, appliance_id="fan_01")

    assert len(filtered) == 2
    assert list(filtered["appliance_id"]) == ["fan_01", "fan_01"]
    pd.testing.assert_frame_equal(sample_history_df, original)


def test_filter_by_start_and_end_inclusive_boundaries(sample_history_df):
    from_start = filter_readings(
        sample_history_df,
        start_time="2026-06-15T10:00:00+00:00",
    )
    assert len(from_start) == 3

    up_to_end = filter_readings(
        sample_history_df,
        end_time=datetime(2026, 6, 15, 12, 0, tzinfo=timezone.utc),
    )
    assert len(up_to_end) == 3

    combined = filter_readings(
        sample_history_df,
        appliance_id="ac_01",
        start_time="2026-06-15T10:00:00+00:00",
        end_time="2026-06-15T14:00:00+00:00",
    )
    assert len(combined) == 2
    assert list(combined["power_w"]) == [900.0, 1100.0]


def test_filter_rejects_naive_timestamps_and_inverted_range(sample_history_df):
    with pytest.raises(ValueError, match="timezone"):
        filter_readings(sample_history_df, start_time="2026-06-15T10:00:00")

    with pytest.raises(ValueError, match="timezone"):
        filter_readings(sample_history_df, end_time=datetime(2026, 6, 15, 12, 0))

    with pytest.raises(ValueError, match="cannot be later"):
        filter_readings(
            sample_history_df,
            start_time="2026-06-15T14:00:00+00:00",
            end_time="2026-06-15T10:00:00+00:00",
        )


def test_filter_no_matching_records_returns_empty_dataframe(sample_history_df):
    no_match = filter_readings(sample_history_df, appliance_id="laptop_01")
    assert no_match.empty
    assert list(no_match.columns) == list(CSV_COLUMNS)

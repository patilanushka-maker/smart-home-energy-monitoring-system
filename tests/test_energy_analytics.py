"""Unit tests for historical simulated energy analytics."""

from datetime import datetime, timezone

import pytest

from home_energy.energy import calculate_energy_kwh
from home_energy.energy_analytics import (
    APPLIANCE_COMPARISON_COLUMNS,
    DEFAULT_ANALYTICS_INTERVAL_HOURS,
    TREND_TABLE_COLUMNS,
    build_energy_analytics_from_df,
    load_energy_analytics,
)
from home_energy.storage import DEFAULT_CSV_PATH, load_readings, save_readings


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


@pytest.fixture
def sample_csv_path(tmp_path):
    csv_path = tmp_path / "history.csv"
    records = [
        # Timestamp 1: total = 1050 W
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1000.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 50.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("tv_01", "Television", 120.0, 0.0, "OFF", "2026-06-15T10:00:00+00:00"),
        # Timestamp 2: total = 1500 W (peak)
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1400.0, "ON", "2026-06-16T12:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 60.0, "ON", "2026-06-16T12:00:00+00:00"),
        _make_reading("lights_01", "Lights", 60.0, 40.0, "ON", "2026-06-16T12:00:00+00:00"),
    ]
    save_readings(records, file_path=csv_path)
    return csv_path


def test_empty_dataset_and_missing_csv_handled_safely(tmp_path):
    missing_path = tmp_path / "does_not_exist.csv"
    result = load_energy_analytics(file_path=missing_path)

    assert result["has_data"] is False
    assert result["data_source"] == "simulated"
    assert result["record_count"] == 0
    assert result["interval_count"] == 0
    assert result["raw_record_count"] == 0
    assert result["total_energy_kwh"] == 0.0
    assert result["average_energy_per_interval_kwh"] == 0.0
    assert result["peak_power_w"] == 0.0
    assert result["peak_timestamp"] is None
    assert list(result["trend_df"].columns) == list(TREND_TABLE_COLUMNS)
    assert list(result["appliance_comparison_df"].columns) == list(
        APPLIANCE_COMPARISON_COLUMNS
    )
    assert not missing_path.exists()


def test_valid_csv_analytics_totals_peak_and_appliance_comparison(sample_csv_path):
    result = load_energy_analytics(file_path=sample_csv_path)

    assert result["has_data"] is True
    assert result["interval_hours"] == DEFAULT_ANALYTICS_INTERVAL_HOURS == 1.0
    assert result["record_count"] == 6
    assert result["interval_count"] == 2
    assert result["period_start"] == "2026-06-15T10:00:00+00:00"
    assert result["period_end"] == "2026-06-16T12:00:00+00:00"

    # Total power across intervals: 1050 W + 1500 W = 2550 W -> 2.55 kWh at 1h interval
    assert result["total_energy_kwh"] == 2.55
    assert result["average_energy_per_interval_kwh"] == 1.275
    assert result["peak_power_w"] == 1500.0
    assert result["peak_timestamp"] == "2026-06-16T12:00:00+00:00"

    trend_df = result["trend_df"]
    assert list(trend_df["Household Power (W)"]) == [1050.0, 1500.0]
    assert list(trend_df["Estimated Energy (kWh)"]) == [1.05, 1.5]
    assert list(trend_df["Reading Count"]) == [3, 3]

    comp_df = result["appliance_comparison_df"]
    assert round(float(comp_df["Total Estimated Energy (kWh)"].sum()), 6) == 2.55
    ac_row = comp_df.loc[comp_df["Appliance Name"] == "Air Conditioner"].iloc[0]
    assert ac_row["Readings"] == 2
    assert ac_row["Average Power (W)"] == 1200.0
    assert ac_row["Peak Power (W)"] == 1400.0
    assert ac_row["Total Estimated Energy (kWh)"] == 2.4


def test_custom_interval_assumption(sample_csv_path):
    result = load_energy_analytics(file_path=sample_csv_path, interval_hours=0.5)
    assert result["interval_hours"] == 0.5
    assert result["total_energy_kwh"] == calculate_energy_kwh(2550.0, 0.5)


def test_date_appliance_and_combined_filters(sample_csv_path):
    date_filtered = load_energy_analytics(
        file_path=sample_csv_path,
        start_time="2026-06-16T00:00:00+00:00",
        end_time="2026-06-16T23:59:59+00:00",
    )
    assert date_filtered["record_count"] == 3
    assert date_filtered["total_energy_kwh"] == 1.5

    app_filtered = load_energy_analytics(
        file_path=sample_csv_path,
        appliance_id="fan_01",
    )
    assert app_filtered["record_count"] == 2
    assert app_filtered["total_energy_kwh"] == 0.11
    assert app_filtered["peak_power_w"] == 60.0

    combined = load_energy_analytics(
        file_path=sample_csv_path,
        appliance_id="ac_01",
        start_time=datetime(2026, 6, 15, 0, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 6, 15, 23, 59, tzinfo=timezone.utc),
    )
    assert combined["record_count"] == 1
    assert combined["total_energy_kwh"] == 1.0
    assert combined["peak_power_w"] == 1000.0


def test_invalid_date_ranges_and_intervals_rejected(sample_csv_path):
    df = load_readings(file_path=sample_csv_path)

    with pytest.raises(ValueError, match="cannot be later"):
        build_energy_analytics_from_df(
            df,
            start_time="2026-06-17T00:00:00+00:00",
            end_time="2026-06-15T00:00:00+00:00",
        )

    with pytest.raises(ValueError, match="timezone"):
        build_energy_analytics_from_df(df, start_time="2026-06-15T00:00:00")

    with pytest.raises(ValueError, match="interval_hours"):
        build_energy_analytics_from_df(df, interval_hours=0)

    with pytest.raises(TypeError, match="interval_hours"):
        build_energy_analytics_from_df(df, interval_hours=True)


def test_zero_power_readings_handled_safely(tmp_path):
    csv_path = tmp_path / "all_off.csv"
    records = [
        _make_reading("tv_01", "Television", 120.0, 0.0, "OFF", "2026-06-15T10:00:00+00:00"),
        _make_reading("washer_01", "Washing Machine", 500.0, 0.0, "OFF", "2026-06-15T10:00:00+00:00"),
    ]
    save_readings(records, file_path=csv_path)

    result = load_energy_analytics(file_path=csv_path)
    assert result["has_data"] is True
    assert result["total_energy_kwh"] == 0.0
    assert result["average_energy_per_interval_kwh"] == 0.0
    assert result["peak_power_w"] == 0.0
    assert result["peak_timestamp"] == "2026-06-15T10:00:00+00:00"


def test_analytics_never_writes_default_csv(sample_csv_path):
    assert not DEFAULT_CSV_PATH.exists()
    _ = load_energy_analytics()
    _ = load_energy_analytics(file_path=sample_csv_path)
    assert not DEFAULT_CSV_PATH.exists()

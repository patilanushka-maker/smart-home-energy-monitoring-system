"""Unit tests for the History & Reports helper module."""

import csv
from datetime import datetime, timezone
import io

import pandas as pd
import pytest

from home_energy.cost import DEFAULT_TARIFF_INR_PER_KWH
from home_energy.history_reports import (
    APPLIANCE_SUMMARY_COLUMNS,
    HISTORY_TABLE_COLUMNS,
    REPORT_EXPORT_FILENAME,
    build_history_report_from_df,
    export_report_to_csv_string,
    load_history_report,
)
from home_energy.storage import CSV_COLUMNS, DEFAULT_CSV_PATH, load_readings, save_readings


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
def sample_history_csv(tmp_path):
    csv_path = tmp_path / "sample_history.csv"
    records = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1000.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 50.0, "ON", "2026-06-15T10:00:00+00:00"),
        _make_reading("tv_01", "Television", 120.0, 0.0, "OFF", "2026-06-15T10:00:00+00:00"),
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1500.0, "ON", "2026-06-16T14:00:00+00:00"),
        _make_reading("fan_01", "Fan", 75.0, 75.0, "ON", "2026-06-16T14:00:00+00:00"),
    ]
    save_readings(records, file_path=csv_path)
    return csv_path


def test_historical_summary_and_appliance_aggregations(sample_history_csv):
    report = load_history_report(file_path=sample_history_csv)
    overview = report["overview"]
    table = report["history_table"]
    app_df = report["appliance_summary_df"]

    assert report["has_data"] is True
    assert report["data_source"] == "simulated"
    assert report["interval_hours"] == 1.0
    assert report["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH == 8.0
    assert report["raw_record_count"] == 5

    # Energies: 1.0 + 0.05 + 0.0 + 1.5 + 0.075 = 2.625 kWh
    # Costs at ₹8/kWh: 8.0 + 0.4 + 0.0 + 12.0 + 0.6 = ₹21.00
    assert overview["total_records"] == 5
    assert overview["total_energy_kwh"] == 2.625
    assert overview["average_energy_per_record_kwh"] == 0.525
    assert overview["total_estimated_cost_inr"] == 21.0

    assert list(table.columns) == list(HISTORY_TABLE_COLUMNS)
    assert list(app_df.columns) == list(APPLIANCE_SUMMARY_COLUMNS)

    ac_row = app_df.loc[app_df["Appliance Name"] == "Air Conditioner"].iloc[0]
    assert ac_row["Readings"] == 2
    assert ac_row["Total Estimated Energy (kWh)"] == 2.5
    assert ac_row["Total Estimated Cost (₹)"] == 20.0

    fan_row = app_df.loc[app_df["Appliance Name"] == "Fan"].iloc[0]
    assert fan_row["Total Estimated Energy (kWh)"] == 0.125
    assert fan_row["Total Estimated Cost (₹)"] == 1.0


def test_date_appliance_status_and_combined_filters(sample_history_csv):
    date_only = load_history_report(
        file_path=sample_history_csv,
        start_time="2026-06-16T00:00:00+00:00",
        end_time="2026-06-16T23:59:59+00:00",
    )
    assert date_only["overview"]["total_records"] == 2
    assert date_only["overview"]["total_energy_kwh"] == 1.575

    app_only = load_history_report(
        file_path=sample_history_csv,
        appliance_id="fan_01",
    )
    assert app_only["overview"]["total_records"] == 2
    assert app_only["overview"]["total_energy_kwh"] == 0.125

    off_only = load_history_report(
        file_path=sample_history_csv,
        status="OFF",
    )
    assert off_only["overview"]["total_records"] == 1
    assert off_only["overview"]["total_energy_kwh"] == 0.0
    assert off_only["overview"]["total_estimated_cost_inr"] == 0.0

    combined = load_history_report(
        file_path=sample_history_csv,
        appliance_id="ac_01",
        status="ON",
        start_time=datetime(2026, 6, 15, 0, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 6, 15, 23, 59, tzinfo=timezone.utc),
    )
    assert combined["overview"]["total_records"] == 1
    assert combined["overview"]["total_energy_kwh"] == 1.0
    assert combined["overview"]["total_estimated_cost_inr"] == 8.0


def test_invalid_date_ranges_and_status_rejected(sample_history_csv):
    df = load_readings(file_path=sample_history_csv)

    with pytest.raises(ValueError, match="cannot be later"):
        build_history_report_from_df(
            df,
            start_time="2026-06-17T00:00:00+00:00",
            end_time="2026-06-15T00:00:00+00:00",
        )

    with pytest.raises(ValueError, match="timezone"):
        build_history_report_from_df(df, start_time="2026-06-15T00:00:00")

    with pytest.raises(ValueError, match="status filter"):
        build_history_report_from_df(df, status="STANDBY")


def test_empty_and_missing_csv_handled_safely(tmp_path):
    missing_path = tmp_path / "missing.csv"
    report = load_history_report(file_path=missing_path)

    assert report["has_data"] is False
    assert report["raw_record_count"] == 0
    assert report["overview"] == {
        "total_records": 0,
        "total_energy_kwh": 0.0,
        "average_energy_per_record_kwh": 0.0,
        "total_estimated_cost_inr": 0.0,
    }
    assert report["history_table"].empty
    assert list(report["history_table"].columns) == list(HISTORY_TABLE_COLUMNS)
    assert not missing_path.exists()


def test_csv_export_content_columns_and_source_file_untouched(sample_history_csv):
    original_bytes = sample_history_csv.read_bytes()
    report = load_history_report(
        file_path=sample_history_csv,
        appliance_id="ac_01",
    )

    csv_text = export_report_to_csv_string(report["history_table"])
    rows = list(csv.reader(io.StringIO(csv_text)))

    assert REPORT_EXPORT_FILENAME == "smart_home_energy_history_report.csv"
    assert rows[0] == list(HISTORY_TABLE_COLUMNS)
    assert len(rows) == 3  # 1 header + 2 AC rows
    assert rows[1][1] == "Air Conditioner"
    assert rows[1][7] == "simulated"

    # Original CSV file on disk must remain byte-for-byte identical
    assert sample_history_csv.read_bytes() == original_bytes


def test_original_dataframe_remains_unchanged(sample_history_csv):
    raw_df = load_readings(file_path=sample_history_csv)
    snapshot = raw_df.copy(deep=True)

    _ = build_history_report_from_df(
        raw_df,
        appliance_id="ac_01",
        status="ON",
    )
    pd.testing.assert_frame_equal(raw_df, snapshot)


def test_invalid_historical_csv_raises_validation_error(tmp_path):
    bad_csv = tmp_path / "corrupted.csv"
    bad_csv.write_text(
        ",".join(CSV_COLUMNS)
        + "\n2026-06-15T10:00:00+00:00,tv_01,Television,120.0,50.0,OFF,simulated\n",
        encoding="utf-8",
    )

    with pytest.raises(ValueError, match="OFF appliance"):
        load_history_report(file_path=bad_csv)


def test_history_reports_never_writes_default_csv(sample_history_csv):
    assert not DEFAULT_CSV_PATH.exists()
    _ = load_history_report()
    report = load_history_report(file_path=sample_history_csv)
    _ = export_report_to_csv_string(report["history_table"])
    assert not DEFAULT_CSV_PATH.exists()

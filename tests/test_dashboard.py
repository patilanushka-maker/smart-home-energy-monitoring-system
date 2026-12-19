"""Unit tests for the Dashboard data assembly helper."""

import pandas as pd

from home_energy.alerts import SEVERITY_INFO, SEVERITY_WARNING
from home_energy.cost import (
    DEFAULT_TARIFF_INR_PER_KWH,
    calculate_electricity_cost,
)
from home_energy.dashboard import (
    APPLIANCE_TABLE_COLUMNS,
    DEFAULT_DASHBOARD_DURATION_HOURS,
    build_dashboard_data,
)
from home_energy.energy import calculate_energy_kwh
from home_energy.storage import DEFAULT_CSV_PATH


def test_dashboard_data_generated_from_simulated_snapshot():
    data = build_dashboard_data(seed=42)

    assert data["data_source"] == "simulated"
    assert data["energy_summary"]["data_source"] == "simulated"
    assert data["cost_summary"]["data_source"] == "simulated"
    assert data["alert_summary"]["data_source"] == "simulated"
    assert data["duration_hours"] == DEFAULT_DASHBOARD_DURATION_HOURS == 1.0
    assert data["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH == 8.0


def test_appliance_and_on_off_counts_are_consistent():
    data = build_dashboard_data(seed=42)
    summary = data["household_summary"]
    table = data["appliance_table"]

    assert summary["appliance_count"] == 7
    assert len(table) == 7
    assert summary["appliances_on"] + summary["appliances_off"] == 7
    assert summary["appliances_on"] == int((table["Status"] == "ON").sum())
    assert summary["appliances_off"] == int((table["Status"] == "OFF").sum())


def test_one_hour_energy_and_default_tariff_cost_calculations():
    data = build_dashboard_data(seed=42)
    table = data["appliance_table"]

    for _, row in table.iterrows():
        expected_kwh = calculate_energy_kwh(row["Current Simulated Power (W)"], 1.0)
        assert row["Estimated 1-Hour Energy (kWh)"] == expected_kwh

    expected_total_kwh = round(
        float(table["Estimated 1-Hour Energy (kWh)"].sum()), 6
    )
    assert data["energy_summary"]["total_energy_kwh"] == expected_total_kwh
    assert data["energy_summary"]["duration_hours"] == 1.0

    expected_total_cost = round(
        sum(
            calculate_electricity_cost(kwh, DEFAULT_TARIFF_INR_PER_KWH)
            for kwh in table["Estimated 1-Hour Energy (kWh)"]
        ),
        2,
    )
    assert data["cost_summary"]["rate_per_kwh"] == DEFAULT_TARIFF_INR_PER_KWH
    assert data["cost_summary"]["total_estimated_cost_inr"] == expected_total_cost


def test_alert_summary_counts_match_generated_alerts():
    # Test multiple seeds to cover both alert and no-alert snapshots
    for seed in (1, 7, 42, 99):
        data = build_dashboard_data(seed=seed)
        alert_summary = data["alert_summary"]
        alerts = alert_summary["alerts"]

        expected_warnings = sum(
            1 for a in alerts if a["severity"] == SEVERITY_WARNING
        )
        expected_infos = sum(
            1 for a in alerts if a["severity"] == SEVERITY_INFO
        )

        assert alert_summary["total_alerts"] == len(alerts)
        assert alert_summary["warning_count"] == expected_warnings
        assert alert_summary["info_count"] == expected_infos
        assert all(a["data_source"] == "simulated" for a in alerts)


def test_appliance_table_columns_and_types():
    data = build_dashboard_data(seed=42)
    table = data["appliance_table"]

    assert isinstance(table, pd.DataFrame)
    assert list(table.columns) == list(APPLIANCE_TABLE_COLUMNS)
    assert pd.api.types.is_numeric_dtype(table["Current Simulated Power (W)"])
    assert pd.api.types.is_numeric_dtype(table["Rated Power (W)"])
    assert pd.api.types.is_numeric_dtype(table["Estimated 1-Hour Energy (kWh)"])


def test_dashboard_generation_does_not_create_or_modify_csv():
    existed_before = DEFAULT_CSV_PATH.exists()
    _ = build_dashboard_data(seed=42)
    _ = build_dashboard_data(seed=99)

    assert DEFAULT_CSV_PATH.exists() == existed_before
    assert not DEFAULT_CSV_PATH.exists()

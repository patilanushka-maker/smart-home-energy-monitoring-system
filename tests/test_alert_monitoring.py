"""Unit tests for the Alerts & Notifications helper module."""

import pandas as pd
import pytest

from home_energy.alert_monitoring import (
    ALERT_TABLE_COLUMNS,
    alerts_to_dataframe,
    build_alert_monitoring_data,
    build_alert_monitoring_from_readings,
    filter_alerts,
    refresh_alert_monitoring_data,
)
from home_energy.alerts import (
    ALERT_TYPE_APPLIANCE_HIGH_POWER,
    ALERT_TYPE_APPLIANCE_POWER_SPIKE,
    ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
    SEVERITY_INFO,
    SEVERITY_WARNING,
)
from home_energy.storage import DEFAULT_CSV_PATH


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


def test_overview_counts_and_all_three_alert_types():
    previous = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 700.0),
        _make_reading("washer_01", "Washing Machine", 800.0, 650.0),
    ]
    current = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1400.0),  # > 1200 W & +100% spike
        _make_reading("washer_01", "Washing Machine", 800.0, 750.0),  # total = 2150 W > 2000 W
    ]

    state = build_alert_monitoring_from_readings(current, previous_readings=previous)
    overview = state["overview"]
    df = state["alerts_df"]

    assert state["data_source"] == "simulated"
    assert state["has_previous_snapshot"] is True
    assert overview["total_alerts"] == 3
    assert overview["warning_count"] == 2
    assert overview["info_count"] == 1
    assert overview["affected_appliance_count"] == 1  # only ac_01 has appliance-level alerts

    assert isinstance(df, pd.DataFrame)
    assert list(df.columns) == list(ALERT_TABLE_COLUMNS)
    assert len(df) == 3
    assert set(df["Alert Type"]) == {
        ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
        ALERT_TYPE_APPLIANCE_HIGH_POWER,
        ALERT_TYPE_APPLIANCE_POWER_SPIKE,
    }


def test_empty_alert_list_handled_cleanly():
    calm_readings = [
        _make_reading("fan_01", "Fan", 75.0, 40.0),
        _make_reading("lights_01", "Lights", 60.0, 30.0),
    ]
    state = build_alert_monitoring_from_readings(calm_readings)

    assert state["overview"] == {
        "total_alerts": 0,
        "warning_count": 0,
        "info_count": 0,
        "affected_appliance_count": 0,
    }
    assert state["alerts"] == []
    assert state["alerts_df"].empty
    assert list(state["alerts_df"].columns) == list(ALERT_TABLE_COLUMNS)
    assert alerts_to_dataframe([]).empty


def test_severity_type_appliance_and_combined_filters():
    previous = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 700.0),
        _make_reading("washer_01", "Washing Machine", 800.0, 400.0),
    ]
    current = [
        _make_reading("ac_01", "Air Conditioner", 1500.0, 1400.0),  # WARNING + INFO
        _make_reading("washer_01", "Washing Machine", 800.0, 750.0),  # INFO (+87.5%) + household WARNING
    ]
    alerts = build_alert_monitoring_from_readings(
        current, previous_readings=previous
    )["alerts"]
    assert len(alerts) == 4

    warnings = filter_alerts(alerts, severity=SEVERITY_WARNING)
    assert len(warnings) == 2
    assert all(a["severity"] == SEVERITY_WARNING for a in warnings)

    infos = filter_alerts(alerts, severity=SEVERITY_INFO)
    assert len(infos) == 2
    assert all(a["severity"] == SEVERITY_INFO for a in infos)

    spikes = filter_alerts(alerts, alert_type=ALERT_TYPE_APPLIANCE_POWER_SPIKE)
    assert len(spikes) == 2

    ac_only = filter_alerts(alerts, appliance_name="Air Conditioner")
    assert len(ac_only) == 2
    assert all(a["appliance_name"] == "Air Conditioner" for a in ac_only)

    combined = filter_alerts(
        alerts,
        severity=SEVERITY_INFO,
        alert_type=ALERT_TYPE_APPLIANCE_POWER_SPIKE,
        appliance_name="Washing Machine",
    )
    assert len(combined) == 1
    assert combined[0]["appliance_name"] == "Washing Machine"

    no_match = filter_alerts(alerts, appliance_name="Laptop")
    assert no_match == []


@pytest.mark.parametrize(
    "kwargs,expected_exc",
    [
        ({"severity": "CRITICAL"}, ValueError),
        ({"alert_type": "UNKNOWN_TYPE"}, ValueError),
        ({"appliance_name": ""}, ValueError),
        ({"appliance_name": "   "}, ValueError),
    ],
)
def test_invalid_filters_rejected_safely(kwargs, expected_exc):
    with pytest.raises(expected_exc):
        filter_alerts([], **kwargs)

    with pytest.raises(TypeError):
        filter_alerts("not-a-list")


def test_refresh_preserves_previous_readings_for_spike_detection():
    initial_state = build_alert_monitoring_data(previous_readings=None, seed=10)
    assert initial_state["has_previous_snapshot"] is False
    assert initial_state["data_source"] == "simulated"

    refreshed_state = refresh_alert_monitoring_data(initial_state, seed=20)
    assert refreshed_state["has_previous_snapshot"] is True
    assert refreshed_state["current_readings"] != initial_state["current_readings"]

    # Verify fresh initial call via refresh_alert_monitoring_data(None) has no fake previous data
    first_via_refresh = refresh_alert_monitoring_data(None, seed=10)
    assert first_via_refresh["has_previous_snapshot"] is False


def test_alert_monitoring_never_writes_default_csv():
    assert not DEFAULT_CSV_PATH.exists()
    state_1 = build_alert_monitoring_data(seed=10)
    _ = refresh_alert_monitoring_data(state_1, seed=20)
    assert not DEFAULT_CSV_PATH.exists()

"""Unit tests for session-based application settings and cross-module integration."""

import copy
import math

import pytest

from home_energy.alert_monitoring import (
    build_alert_monitoring_data,
    refresh_alert_monitoring_data,
)
from home_energy.alerts import (
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
)
from home_energy.appliance_monitoring import build_appliance_monitoring_data
from home_energy.cost import DEFAULT_TARIFF_INR_PER_KWH
from home_energy.dashboard import build_dashboard_data
from home_energy.electricity_cost import (
    build_historical_cost_data,
    build_snapshot_cost_data,
)
from home_energy.history_reports import load_history_report
from home_energy.settings import (
    REQUIRED_SETTING_KEYS,
    SETTINGS_SESSION_KEY,
    get_active_settings,
    get_default_settings,
    reset_settings,
    update_settings,
    validate_settings,
)
from home_energy.storage import DEFAULT_CSV_PATH, save_readings


def test_default_settings_match_existing_module_constants():
    defaults = get_default_settings()
    assert defaults == {
        "tariff_inr_per_kwh": DEFAULT_TARIFF_INR_PER_KWH,
        "household_high_power_w": DEFAULT_HOUSEHOLD_HIGH_POWER_W,
        "appliance_high_power_w": DEFAULT_APPLIANCE_HIGH_POWER_W,
        "power_spike_percent": DEFAULT_POWER_SPIKE_PERCENT,
    }
    assert defaults["tariff_inr_per_kwh"] == 8.0
    assert defaults["household_high_power_w"] == 2000.0
    assert defaults["appliance_high_power_w"] == 1200.0
    assert defaults["power_spike_percent"] == 50.0


def test_valid_custom_tariff_and_thresholds():
    custom = {
        "tariff_inr_per_kwh": 12.5,
        "household_high_power_w": 1500.0,
        "appliance_high_power_w": 800.0,
        "power_spike_percent": 25.0,
    }
    validated = validate_settings(custom)
    assert validated == custom


@pytest.mark.parametrize("field", REQUIRED_SETTING_KEYS)
@pytest.mark.parametrize(
    "bad_val,expected_exc",
    [
        (-1.0, ValueError),
        (0, ValueError),
        (0.0, ValueError),
        (math.nan, ValueError),
        (math.inf, ValueError),
        (-math.inf, ValueError),
        (True, TypeError),
        (False, TypeError),
        ("10", TypeError),
        ("invalid", TypeError),
        (None, TypeError),
    ],
)
def test_invalid_setting_values_rejected(field, bad_val, expected_exc):
    candidate = get_default_settings()
    candidate[field] = bad_val
    with pytest.raises(expected_exc):
        validate_settings(candidate)


def test_missing_keys_and_non_dict_rejected():
    with pytest.raises(TypeError):
        validate_settings("not-a-dict")

    for missing_key in REQUIRED_SETTING_KEYS:
        partial = get_default_settings()
        del partial[missing_key]
        with pytest.raises(ValueError, match="Missing required setting keys"):
            validate_settings(partial)


def test_update_and_reset_settings_preserve_immutability_and_defaults():
    initial = get_default_settings()
    initial_copy = copy.deepcopy(initial)

    updated = update_settings(
        initial,
        {"tariff_inr_per_kwh": 10.0, "household_high_power_w": 1800.0},
    )
    assert initial == initial_copy
    assert updated["tariff_inr_per_kwh"] == 10.0
    assert updated["household_high_power_w"] == 1800.0
    assert updated["appliance_high_power_w"] == 1200.0
    assert updated["power_spike_percent"] == 50.0

    restored = reset_settings()
    assert restored == get_default_settings()
    assert DEFAULT_TARIFF_INR_PER_KWH == 8.0
    assert DEFAULT_HOUSEHOLD_HIGH_POWER_W == 2000.0
    assert DEFAULT_APPLIANCE_HIGH_POWER_W == 1200.0
    assert DEFAULT_POWER_SPIKE_PERCENT == 50.0


def test_get_active_settings_reads_session_state_or_defaults():
    empty_session: dict = {}
    assert get_active_settings(empty_session) == get_default_settings()
    assert get_active_settings(None) == get_default_settings()

    custom = update_settings(None, {"tariff_inr_per_kwh": 11.25})
    session = {SETTINGS_SESSION_KEY: custom}
    assert get_active_settings(session)["tariff_inr_per_kwh"] == 11.25


def test_custom_tariff_affects_cost_helpers_and_historical_estimates(tmp_path):
    default_dash = build_dashboard_data(seed=42)
    custom_dash = build_dashboard_data(seed=42, rate_per_kwh=16.0)
    assert custom_dash["cost_summary"]["rate_per_kwh"] == 16.0
    assert (
        custom_dash["cost_summary"]["total_estimated_cost_inr"]
        > default_dash["cost_summary"]["total_estimated_cost_inr"]
    )

    custom_app = build_appliance_monitoring_data(seed=42, rate_per_kwh=12.0)
    assert custom_app["rate_per_kwh"] == 12.0

    custom_cost = build_snapshot_cost_data(seed=42, rate_per_kwh=12.0)
    assert custom_cost["rate_per_kwh"] == 12.0

    csv_path = tmp_path / "hist.csv"
    save_readings(
        [
            {
                "timestamp": "2026-06-15T10:00:00+00:00",
                "appliance_id": "ac_01",
                "appliance_name": "Air Conditioner",
                "rated_power_w": 1500.0,
                "power_w": 1000.0,
                "status": "ON",
                "data_source": "simulated",
            }
        ],
        file_path=csv_path,
    )
    hist_cost = build_historical_cost_data(file_path=csv_path, rate_per_kwh=12.0)
    assert hist_cost["total_estimated_cost_inr"] == 12.0

    hist_report = load_history_report(file_path=csv_path, rate_per_kwh=12.0)
    assert hist_report["overview"]["total_estimated_cost_inr"] == 12.0


def test_custom_alert_thresholds_affect_dashboard_and_alert_monitoring():
    # With default thresholds (2000 W / 1200 W), seed=42 triggers 0 alerts.
    default_dash = build_dashboard_data(seed=42)
    assert default_dash["alert_summary"]["total_alerts"] == 0

    # With stricter custom thresholds, the same seed triggers alerts.
    strict_dash = build_dashboard_data(
        seed=42,
        household_threshold_w=500.0,
        appliance_threshold_w=400.0,
    )
    assert strict_dash["alert_summary"]["total_alerts"] >= 2

    state_1 = build_alert_monitoring_data(
        seed=10,
        household_threshold_w=500.0,
        appliance_threshold_w=400.0,
        spike_percent=10.0,
    )
    state_2 = refresh_alert_monitoring_data(
        state_1,
        seed=20,
        household_threshold_w=500.0,
        appliance_threshold_w=400.0,
        spike_percent=10.0,
    )
    assert state_2["thresholds"]["household_high_power_w"] == 500.0
    assert state_2["thresholds"]["appliance_high_power_w"] == 400.0
    assert state_2["thresholds"]["power_spike_percent"] == 10.0
    assert state_2["overview"]["total_alerts"] > 0


def test_settings_never_write_default_csv():
    assert not DEFAULT_CSV_PATH.exists()
    _ = update_settings(None, {"tariff_inr_per_kwh": 9.5})
    _ = reset_settings()
    assert not DEFAULT_CSV_PATH.exists()

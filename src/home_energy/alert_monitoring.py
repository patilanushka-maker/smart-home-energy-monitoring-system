"""Reusable view-model and filtering helpers for the Alerts & Notifications page.

Combines existing Phase 2 (simulator), Phase 3 (validation), and Phase 6 (alerts)
modules without duplicating alert logic or writing to CSV storage. All alerts
are software-simulated records and do not represent real electrical faults.
"""

from typing import Any

import pandas as pd

from home_energy.alerts import (
    ALERT_TYPE_APPLIANCE_HIGH_POWER,
    ALERT_TYPE_APPLIANCE_POWER_SPIKE,
    ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
    SEVERITY_INFO,
    SEVERITY_WARNING,
    evaluate_alerts,
)
from home_energy.simulator import generate_household_snapshot
from home_energy.validation import EXPECTED_DATA_SOURCE, validate_readings

ALERT_TABLE_COLUMNS: tuple[str, ...] = (
    "Alert Type",
    "Severity",
    "Appliance",
    "Current Simulated Power (W)",
    "Threshold",
    "Timestamp",
    "Message",
)

VALID_SEVERITY_FILTERS: tuple[str, ...] = (
    "All",
    SEVERITY_WARNING,
    SEVERITY_INFO,
)

VALID_ALERT_TYPE_FILTERS: tuple[str, ...] = (
    "All",
    ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
    ALERT_TYPE_APPLIANCE_HIGH_POWER,
    ALERT_TYPE_APPLIANCE_POWER_SPIKE,
)


def _format_threshold(alert: dict[str, Any]) -> str:
    """Format an alert threshold with appropriate unit (W or %)."""
    if alert["alert_type"] == ALERT_TYPE_APPLIANCE_POWER_SPIKE:
        return f"{alert['threshold']:.1f}%"
    return f"{alert['threshold']:.2f} W"


def alerts_to_dataframe(alerts: list[dict[str, Any]]) -> pd.DataFrame:
    """Convert a list of simulated alert records into a display DataFrame."""
    if not isinstance(alerts, list):
        raise TypeError("alerts must be a list of alert dictionaries.")

    if not alerts:
        return pd.DataFrame(columns=list(ALERT_TABLE_COLUMNS))

    rows = [
        {
            "Alert Type": alert["alert_type"],
            "Severity": alert["severity"],
            "Appliance": alert["appliance_name"] or "Household (Total)",
            "Current Simulated Power (W)": round(float(alert["current_power_w"]), 2),
            "Threshold": _format_threshold(alert),
            "Timestamp": alert["timestamp"],
            "Message": alert["message"],
        }
        for alert in alerts
    ]
    return pd.DataFrame(rows, columns=list(ALERT_TABLE_COLUMNS))


def build_alert_monitoring_from_readings(
    current_readings: list[dict[str, Any]],
    *,
    previous_readings: list[dict[str, Any]] | None = None,
    timestamp: str | None = None,
    household_threshold_w: float = DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    appliance_threshold_w: float = DEFAULT_APPLIANCE_HIGH_POWER_W,
    spike_percent: float = DEFAULT_POWER_SPIKE_PERCENT,
) -> dict[str, Any]:
    """Validate readings, evaluate simulated alerts, and assemble overview metrics."""
    curr_validation = validate_readings(current_readings)
    if not curr_validation["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}"
            for err in curr_validation["errors"]
        )
        raise ValueError(f"Invalid current_readings for alert monitoring: {details}")

    if previous_readings is not None:
        prev_validation = validate_readings(previous_readings)
        if not prev_validation["is_valid"]:
            details = "; ".join(
                f"index {err['index']}: {err['reason']}"
                for err in prev_validation["errors"]
            )
            raise ValueError(
                f"Invalid previous_readings for alert monitoring: {details}"
            )

    alerts = evaluate_alerts(
        current_readings,
        previous_readings=previous_readings,
        household_threshold_w=household_threshold_w,
        appliance_threshold_w=appliance_threshold_w,
        spike_percent=spike_percent,
    )

    warning_count = sum(1 for a in alerts if a["severity"] == SEVERITY_WARNING)
    info_count = sum(1 for a in alerts if a["severity"] == SEVERITY_INFO)
    affected_appliance_ids = {
        a["appliance_id"] for a in alerts if a["appliance_id"] is not None
    }

    resolved_timestamp = (
        timestamp
        if timestamp is not None
        else (current_readings[0]["timestamp"] if current_readings else "")
    )

    return {
        "timestamp": resolved_timestamp,
        "data_source": EXPECTED_DATA_SOURCE,
        "current_readings": [dict(r) for r in current_readings],
        "has_previous_snapshot": previous_readings is not None,
        "overview": {
            "total_alerts": len(alerts),
            "warning_count": warning_count,
            "info_count": info_count,
            "affected_appliance_count": len(affected_appliance_ids),
        },
        "thresholds": {
            "household_high_power_w": float(household_threshold_w),
            "appliance_high_power_w": float(appliance_threshold_w),
            "power_spike_percent": float(spike_percent),
        },
        "alerts": alerts,
        "alerts_df": alerts_to_dataframe(alerts),
    }


def build_alert_monitoring_data(
    *,
    previous_readings: list[dict[str, Any]] | None = None,
    seed: int | None = None,
    appliances: list[dict[str, Any]] | None = None,
    household_threshold_w: float = DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    appliance_threshold_w: float = DEFAULT_APPLIANCE_HIGH_POWER_W,
    spike_percent: float = DEFAULT_POWER_SPIKE_PERCENT,
) -> dict[str, Any]:
    """Generate a fresh simulated snapshot and evaluate alerts without CSV writes."""
    snapshot = generate_household_snapshot(appliances=appliances, seed=seed)
    return build_alert_monitoring_from_readings(
        snapshot["readings"],
        previous_readings=previous_readings,
        timestamp=snapshot["timestamp"],
        household_threshold_w=household_threshold_w,
        appliance_threshold_w=appliance_threshold_w,
        spike_percent=spike_percent,
    )


def refresh_alert_monitoring_data(
    existing_state: dict[str, Any] | None,
    *,
    seed: int | None = None,
    appliances: list[dict[str, Any]] | None = None,
    household_threshold_w: float = DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    appliance_threshold_w: float = DEFAULT_APPLIANCE_HIGH_POWER_W,
    spike_percent: float = DEFAULT_POWER_SPIKE_PERCENT,
) -> dict[str, Any]:
    """Preserve prior readings (when present) and evaluate a fresh snapshot.

    Never fabricates fake previous readings: when ``existing_state`` is None,
    ``previous_readings`` remains None.
    """
    previous_readings = None
    if existing_state is not None:
        if not isinstance(existing_state, dict) or "current_readings" not in existing_state:
            raise TypeError(
                "existing_state must be None or a valid alert monitoring state dictionary."
            )
        previous_readings = existing_state["current_readings"]

    return build_alert_monitoring_data(
        previous_readings=previous_readings,
        seed=seed,
        appliances=appliances,
        household_threshold_w=household_threshold_w,
        appliance_threshold_w=appliance_threshold_w,
        spike_percent=spike_percent,
    )


def filter_alerts(
    alerts: list[dict[str, Any]],
    *,
    severity: str = "All",
    alert_type: str = "All",
    appliance_name: str = "All",
) -> list[dict[str, Any]]:
    """Filter simulated alerts by severity, alert_type, and/or appliance_name."""
    if not isinstance(alerts, list):
        raise TypeError("alerts must be a list of alert dictionaries.")
    if severity not in VALID_SEVERITY_FILTERS:
        raise ValueError(
            f"severity filter must be one of {VALID_SEVERITY_FILTERS}, got {severity!r}."
        )
    if alert_type not in VALID_ALERT_TYPE_FILTERS:
        raise ValueError(
            f"alert_type filter must be one of {VALID_ALERT_TYPE_FILTERS}, got {alert_type!r}."
        )
    if not isinstance(appliance_name, str) or not appliance_name.strip():
        raise ValueError("appliance_name filter must be a non-empty string.")

    filtered: list[dict[str, Any]] = []
    for alert in alerts:
        if severity != "All" and alert.get("severity") != severity:
            continue
        if alert_type != "All" and alert.get("alert_type") != alert_type:
            continue
        if appliance_name != "All":
            if alert.get("appliance_name") != appliance_name:
                continue
        filtered.append(dict(alert))

    return filtered

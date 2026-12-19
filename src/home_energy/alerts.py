"""Threshold-based alert generation for simulated household energy readings.

All thresholds are illustrative software defaults — not electrical safety
limits or utility recommendations. Alerts are structured in-memory records
for later UI display and do not detect real electrical faults or send
external notifications (email, SMS, or push).
"""

from datetime import datetime, timezone
import math
from typing import Any

from home_energy.validation import EXPECTED_DATA_SOURCE, validate_readings

# Illustrative software default thresholds (not electrical safety limits).
DEFAULT_HOUSEHOLD_HIGH_POWER_W: float = 2000.0
DEFAULT_APPLIANCE_HIGH_POWER_W: float = 1200.0
DEFAULT_POWER_SPIKE_PERCENT: float = 50.0

ALERT_TYPE_HOUSEHOLD_HIGH_POWER = "HOUSEHOLD_HIGH_POWER"
ALERT_TYPE_APPLIANCE_HIGH_POWER = "APPLIANCE_HIGH_POWER"
ALERT_TYPE_APPLIANCE_POWER_SPIKE = "APPLIANCE_POWER_SPIKE"

SEVERITY_WARNING = "WARNING"
SEVERITY_INFO = "INFO"


def _validate_positive_threshold(value: Any, field_name: str) -> float:
    """Validate that a threshold is a finite, strictly positive number (not bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field_name} must be a numeric value (not bool).")
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")
    if value <= 0:
        raise ValueError(f"{field_name} must be greater than 0.")
    return float(value)


def _validate_reading_batch(readings: list[dict[str, Any]], label: str) -> None:
    """Validate a list of readings using Phase 3 validation."""
    result = validate_readings(readings)
    if not result["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}" for err in result["errors"]
        )
        raise ValueError(f"Invalid {label}: {details}")


def _build_alert_record(
    *,
    alert_type: str,
    severity: str,
    message: str,
    timestamp: str,
    appliance_id: str | None,
    appliance_name: str | None,
    current_power_w: float,
    threshold: float,
) -> dict[str, Any]:
    """Build a standardized simulated alert dictionary."""
    scope_id = appliance_id if appliance_id is not None else "household"
    alert_id = f"{alert_type}:{scope_id}:{timestamp}"
    return {
        "alert_id": alert_id,
        "alert_type": alert_type,
        "severity": severity,
        "message": message,
        "timestamp": timestamp,
        "appliance_id": appliance_id,
        "appliance_name": appliance_name,
        "current_power_w": round(float(current_power_w), 2),
        "threshold": round(float(threshold), 2),
        "data_source": EXPECTED_DATA_SOURCE,
    }


def check_household_high_power(
    readings: list[dict[str, Any]],
    threshold_w: int | float = DEFAULT_HOUSEHOLD_HIGH_POWER_W,
) -> list[dict[str, Any]]:
    """Generate an alert if total simulated household power exceeds threshold_w."""
    threshold = _validate_positive_threshold(threshold_w, "threshold_w")
    _validate_reading_batch(readings, "readings")

    if not readings:
        return []

    total_power_w = round(sum(float(r["power_w"]) for r in readings), 2)
    if total_power_w <= threshold:
        return []

    timestamp = readings[0]["timestamp"] if readings else datetime.now(timezone.utc).isoformat()
    message = (
        f"Simulated total household power ({total_power_w:.2f} W) "
        f"exceeded the {threshold:.2f} W threshold."
    )
    return [
        _build_alert_record(
            alert_type=ALERT_TYPE_HOUSEHOLD_HIGH_POWER,
            severity=SEVERITY_WARNING,
            message=message,
            timestamp=timestamp,
            appliance_id=None,
            appliance_name=None,
            current_power_w=total_power_w,
            threshold=threshold,
        )
    ]


def check_appliance_high_power(
    readings: list[dict[str, Any]],
    threshold_w: int | float = DEFAULT_APPLIANCE_HIGH_POWER_W,
) -> list[dict[str, Any]]:
    """Generate alerts for individual appliances exceeding threshold_w."""
    threshold = _validate_positive_threshold(threshold_w, "threshold_w")
    _validate_reading_batch(readings, "readings")

    alerts: list[dict[str, Any]] = []
    seen_appliances: set[str] = set()

    for reading in readings:
        appliance_id = reading["appliance_id"]
        if appliance_id in seen_appliances:
            continue

        power_w = round(float(reading["power_w"]), 2)
        if power_w <= threshold:
            continue

        seen_appliances.add(appliance_id)
        message = (
            f"Simulated power for {reading['appliance_name']} ({appliance_id}) "
            f"reached {power_w:.2f} W, exceeding the {threshold:.2f} W threshold."
        )
        alerts.append(
            _build_alert_record(
                alert_type=ALERT_TYPE_APPLIANCE_HIGH_POWER,
                severity=SEVERITY_WARNING,
                message=message,
                timestamp=reading["timestamp"],
                appliance_id=appliance_id,
                appliance_name=reading["appliance_name"],
                current_power_w=power_w,
                threshold=threshold,
            )
        )

    return alerts


def check_power_spikes(
    current_readings: list[dict[str, Any]],
    previous_readings: list[dict[str, Any]],
    spike_percent: int | float = DEFAULT_POWER_SPIKE_PERCENT,
) -> list[dict[str, Any]]:
    """Detect simulated appliance power increases above spike_percent.

    Matches appliances by ``appliance_id``, ignores appliances without a
    matching previous reading, and safely skips previous power equal to 0 W.
    Alerts indicate a simulated power increase only, not an electrical fault.
    """
    threshold_pct = _validate_positive_threshold(spike_percent, "spike_percent")
    _validate_reading_batch(current_readings, "current_readings")
    _validate_reading_batch(previous_readings, "previous_readings")

    if not current_readings or not previous_readings:
        return []

    previous_by_id = {
        reading["appliance_id"]: reading for reading in previous_readings
    }

    alerts: list[dict[str, Any]] = []
    seen_appliances: set[str] = set()

    for current in current_readings:
        appliance_id = current["appliance_id"]
        if appliance_id in seen_appliances or appliance_id not in previous_by_id:
            continue

        previous_power = float(previous_by_id[appliance_id]["power_w"])
        if previous_power == 0.0:
            continue

        current_power = float(current["power_w"])
        percent_increase = ((current_power - previous_power) / previous_power) * 100.0
        if percent_increase <= threshold_pct:
            continue

        seen_appliances.add(appliance_id)
        message = (
            f"Simulated power increase detected for {current['appliance_name']} "
            f"({appliance_id}): rose by {percent_increase:.1f}% "
            f"(from {previous_power:.2f} W to {current_power:.2f} W, "
            f"above {threshold_pct:.1f}% threshold)."
        )
        alerts.append(
            _build_alert_record(
                alert_type=ALERT_TYPE_APPLIANCE_POWER_SPIKE,
                severity=SEVERITY_INFO,
                message=message,
                timestamp=current["timestamp"],
                appliance_id=appliance_id,
                appliance_name=current["appliance_name"],
                current_power_w=current_power,
                threshold=threshold_pct,
            )
        )

    return alerts


def evaluate_alerts(
    readings: list[dict[str, Any]],
    *,
    previous_readings: list[dict[str, Any]] | None = None,
    household_threshold_w: int | float = DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    appliance_threshold_w: int | float = DEFAULT_APPLIANCE_HIGH_POWER_W,
    spike_percent: int | float = DEFAULT_POWER_SPIKE_PERCENT,
) -> list[dict[str, Any]]:
    """Evaluate all configured alert rules and return deduplicated alert records.

    Args:
        readings: Current list of simulated appliance readings.
        previous_readings: Optional previous readings list for spike detection.
        household_threshold_w: Household total power threshold in watts.
        appliance_threshold_w: Individual appliance power threshold in watts.
        spike_percent: Percentage increase threshold for simulated power spikes.

    Returns:
        List of standardized alert dictionaries (empty list if none triggered).
    """
    _validate_positive_threshold(household_threshold_w, "household_threshold_w")
    _validate_positive_threshold(appliance_threshold_w, "appliance_threshold_w")
    _validate_positive_threshold(spike_percent, "spike_percent")
    _validate_reading_batch(readings, "readings")
    if previous_readings is not None:
        _validate_reading_batch(previous_readings, "previous_readings")

    candidates: list[dict[str, Any]] = []
    candidates.extend(
        check_household_high_power(readings, threshold_w=household_threshold_w)
    )
    candidates.extend(
        check_appliance_high_power(readings, threshold_w=appliance_threshold_w)
    )
    if previous_readings is not None:
        candidates.extend(
            check_power_spikes(
                readings,
                previous_readings,
                spike_percent=spike_percent,
            )
        )

    deduped: list[dict[str, Any]] = []
    seen_keys: set[tuple[str, str | None]] = set()
    for alert in candidates:
        key = (alert["alert_type"], alert["appliance_id"])
        if key not in seen_keys:
            seen_keys.add(key)
            deduped.append(alert)

    return deduped

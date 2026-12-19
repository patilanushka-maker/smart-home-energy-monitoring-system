"""Session-based application configuration and validation for Smart Home Energy Monitoring.

Reuses existing illustrative default constants from ``cost.py`` and ``alerts.py``
without modifying them. Settings live in Streamlit session state only and are
never persisted to CSV files, config files, or databases.
"""

import math
from typing import Any

from home_energy.alerts import (
    DEFAULT_APPLIANCE_HIGH_POWER_W,
    DEFAULT_HOUSEHOLD_HIGH_POWER_W,
    DEFAULT_POWER_SPIKE_PERCENT,
)
from home_energy.cost import DEFAULT_TARIFF_INR_PER_KWH

SETTINGS_SESSION_KEY = "app_settings"

REQUIRED_SETTING_KEYS: tuple[str, ...] = (
    "tariff_inr_per_kwh",
    "household_high_power_w",
    "appliance_high_power_w",
    "power_spike_percent",
)


def _validate_positive_setting(value: Any, field_name: str) -> float:
    """Validate that a setting value is a finite, strictly positive number (not bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(
            f"{field_name} must be a numeric value (not bool or string)."
        )
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")
    if value <= 0:
        raise ValueError(f"{field_name} must be greater than 0.")
    return round(float(value), 2)


def get_default_settings() -> dict[str, float]:
    """Return a fresh dictionary of the original illustrative project defaults."""
    return {
        "tariff_inr_per_kwh": float(DEFAULT_TARIFF_INR_PER_KWH),
        "household_high_power_w": float(DEFAULT_HOUSEHOLD_HIGH_POWER_W),
        "appliance_high_power_w": float(DEFAULT_APPLIANCE_HIGH_POWER_W),
        "power_spike_percent": float(DEFAULT_POWER_SPIKE_PERCENT),
    }


def validate_settings(config: dict[str, Any]) -> dict[str, float]:
    """Validate a complete configuration dictionary without silently replacing invalid values.

    Raises:
        TypeError: If ``config`` is not a dict or a field has a non-numeric/bool type.
        ValueError: If required keys are missing or values are non-positive / non-finite.
    """
    if not isinstance(config, dict):
        raise TypeError("Settings configuration must be a dictionary.")

    missing = [key for key in REQUIRED_SETTING_KEYS if key not in config]
    if missing:
        raise ValueError(
            f"Missing required setting keys: {', '.join(missing)}"
        )

    return {
        key: _validate_positive_setting(config[key], key)
        for key in REQUIRED_SETTING_KEYS
    }


def update_settings(
    current_settings: dict[str, Any] | None,
    updates: dict[str, Any],
) -> dict[str, float]:
    """Return a newly validated settings dict with ``updates`` applied.

    Does not mutate ``current_settings`` or ``updates``.
    """
    if not isinstance(updates, dict):
        raise TypeError("Settings updates must be a dictionary.")

    base = (
        get_default_settings()
        if current_settings is None
        else validate_settings(current_settings)
    )
    merged = dict(base)
    merged.update(updates)
    return validate_settings(merged)


def reset_settings() -> dict[str, float]:
    """Restore and return the original project default settings."""
    return get_default_settings()


def get_active_settings(session_state: Any | None = None) -> dict[str, float]:
    """Retrieve validated active settings from session_state, or project defaults."""
    if session_state is not None and SETTINGS_SESSION_KEY in session_state:
        return validate_settings(dict(session_state[SETTINGS_SESSION_KEY]))
    return get_default_settings()

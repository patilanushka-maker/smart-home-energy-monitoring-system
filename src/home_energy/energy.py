"""Simulated electricity energy consumption calculations (kWh).

All calculations in this module operate on software-simulated power readings.
Household energy totals assume a simplified constant-power duration model and
do not represent continuous real-world electrical metering.
"""

import math
from typing import Any

from home_energy.validation import (
    EXPECTED_DATA_SOURCE,
    validate_reading,
    validate_readings,
)

ENERGY_PRECISION = 6


def _validate_non_negative_number(value: Any, field_name: str) -> float:
    """Validate that value is a finite, non-negative numeric value (not bool)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{field_name} must be a numeric value (not bool).")
    if not math.isfinite(value):
        raise ValueError(f"{field_name} must be a finite number.")
    if value < 0:
        raise ValueError(f"{field_name} must be non-negative.")
    return float(value)


def calculate_energy_kwh(
    power_w: int | float,
    duration_hours: int | float,
) -> float:
    """Calculate simulated energy consumption in kilowatt-hours (kWh).

    Formula:
        Energy (kWh) = Power (W) * Duration (hours) / 1000

    Args:
        power_w: Power in watts (finite, non-negative number).
        duration_hours: Operating duration in hours (finite, non-negative number).

    Returns:
        Simulated energy consumption in kWh, rounded to 6 decimal places.
    """
    power = _validate_non_negative_number(power_w, "power_w")
    duration = _validate_non_negative_number(duration_hours, "duration_hours")

    if power == 0.0 or duration == 0.0:
        return 0.0

    return round((power * duration) / 1000.0, ENERGY_PRECISION)


def calculate_appliance_energy(
    reading: dict[str, Any],
    duration_hours: int | float,
) -> dict[str, Any]:
    """Calculate simulated energy consumption for a single validated reading.

    Args:
        reading: Simulated appliance reading dictionary (validated via Phase 3).
        duration_hours: Duration in hours over which the simulated power applies.

    Returns:
        Dictionary with appliance identifiers, power, duration, energy_kwh,
        and ``data_source="simulated"``. Original reading is never modified.
    """
    validate_reading(reading)
    duration = _validate_non_negative_number(duration_hours, "duration_hours")
    power_w = float(reading["power_w"])
    energy_kwh = calculate_energy_kwh(power_w, duration)

    return {
        "appliance_id": reading["appliance_id"],
        "appliance_name": reading["appliance_name"],
        "power_w": power_w,
        "duration_hours": duration,
        "energy_kwh": energy_kwh,
        "data_source": EXPECTED_DATA_SOURCE,
    }


def calculate_household_energy(
    readings: list[dict[str, Any]],
    duration_hours: int | float,
) -> dict[str, Any]:
    """Calculate simulated energy for multiple appliance readings over one duration.

    Simplified Simulation Assumption:
        All readings are treated as constant power values over the same
        ``duration_hours``. This is a simplified software simulation model,
        not continuous real-world energy metering.

    Args:
        readings: List of simulated reading dictionaries (empty list allowed).
        duration_hours: Common duration in hours (finite, non-negative number).

    Returns:
        Dictionary containing ``appliance_count``, ``duration_hours``,
        ``total_energy_kwh``, ``appliances`` (per-appliance results), and
        ``data_source="simulated"``. Original input records are never modified.
    """
    duration = _validate_non_negative_number(duration_hours, "duration_hours")
    validation_result = validate_readings(readings)
    if not validation_result["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}"
            for err in validation_result["errors"]
        )
        raise ValueError(
            f"Invalid readings cannot be used for energy calculation: {details}"
        )

    appliances = [
        calculate_appliance_energy(reading, duration) for reading in readings
    ]
    total_energy_kwh = round(
        sum(item["energy_kwh"] for item in appliances),
        ENERGY_PRECISION,
    )

    return {
        "appliance_count": len(appliances),
        "duration_hours": duration,
        "total_energy_kwh": total_energy_kwh,
        "appliances": appliances,
        "data_source": EXPECTED_DATA_SOURCE,
    }

"""Estimated electricity cost calculations (INR) for simulated energy usage.

All costs produced by this module are software-simulated estimates using a
single flat tariff rate. They do not represent actual utility bills, slab
tariffs, time-of-day pricing, taxes, fixed charges, or certified measurements.
"""

import math
from typing import Any

from home_energy.validation import EXPECTED_DATA_SOURCE

# Illustrative example default tariff in INR per kWh.
# Actual electricity tariffs vary by location, utility provider, consumer
# category, and billing slabs. This is NOT an official or universal tariff.
DEFAULT_TARIFF_INR_PER_KWH: float = 8.0
COST_PRECISION = 2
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


def _validate_appliance_energy_record(record: dict[str, Any]) -> None:
    """Validate an appliance energy result dictionary from Phase 4."""
    if not isinstance(record, dict):
        raise TypeError("Appliance energy input must be a dictionary.")

    required_keys = ("appliance_id", "appliance_name", "energy_kwh", "data_source")
    missing = [key for key in required_keys if key not in record]
    if missing:
        raise ValueError(
            f"Missing required appliance energy fields: {', '.join(missing)}"
        )

    appliance_id = record["appliance_id"]
    if not isinstance(appliance_id, str) or not appliance_id.strip():
        raise ValueError("appliance_id must be a non-empty string.")

    appliance_name = record["appliance_name"]
    if not isinstance(appliance_name, str) or not appliance_name.strip():
        raise ValueError("appliance_name must be a non-empty string.")

    _validate_non_negative_number(record["energy_kwh"], "energy_kwh")

    if record["data_source"] != EXPECTED_DATA_SOURCE:
        raise ValueError(
            f"data_source must be {EXPECTED_DATA_SOURCE!r}, got {record['data_source']!r}."
        )


def calculate_electricity_cost(
    energy_kwh: int | float,
    rate_per_kwh: int | float = DEFAULT_TARIFF_INR_PER_KWH,
) -> float:
    """Calculate estimated electricity cost in INR using a flat tariff rate.

    Formula:
        Cost (INR) = Energy (kWh) * Tariff (INR/kWh)

    Args:
        energy_kwh: Simulated energy consumption in kWh (finite, non-negative).
        rate_per_kwh: Flat tariff rate in INR per kWh (finite, non-negative).
            Defaults to ``DEFAULT_TARIFF_INR_PER_KWH`` (illustrative ₹8.00/kWh).

    Returns:
        Estimated electricity cost in INR, rounded to 2 decimal places.
    """
    energy = _validate_non_negative_number(energy_kwh, "energy_kwh")
    rate = _validate_non_negative_number(rate_per_kwh, "rate_per_kwh")

    if energy == 0.0 or rate == 0.0:
        return 0.0

    return round(energy * rate, COST_PRECISION)


def calculate_appliance_cost(
    appliance_energy: dict[str, Any],
    rate_per_kwh: int | float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Calculate estimated cost (INR) for one appliance from its Phase 4 energy result.

    Args:
        appliance_energy: Valid appliance energy dictionary from ``energy.py``.
        rate_per_kwh: Flat tariff rate in INR per kWh.

    Returns:
        Dictionary containing ``appliance_id``, ``appliance_name``,
        ``energy_kwh``, ``rate_per_kwh``, ``estimated_cost_inr``, and
        ``data_source="simulated"``. Original input is never modified.
    """
    _validate_appliance_energy_record(appliance_energy)
    rate = _validate_non_negative_number(rate_per_kwh, "rate_per_kwh")
    energy_kwh = float(appliance_energy["energy_kwh"])
    estimated_cost_inr = calculate_electricity_cost(energy_kwh, rate)

    return {
        "appliance_id": appliance_energy["appliance_id"],
        "appliance_name": appliance_energy["appliance_name"],
        "energy_kwh": energy_kwh,
        "rate_per_kwh": rate,
        "estimated_cost_inr": estimated_cost_inr,
        "data_source": EXPECTED_DATA_SOURCE,
    }


def calculate_household_cost(
    household_energy: dict[str, Any],
    rate_per_kwh: int | float = DEFAULT_TARIFF_INR_PER_KWH,
) -> dict[str, Any]:
    """Calculate estimated household electricity cost (INR) from a Phase 4 summary.

    Flat-Tariff Limitation:
        Applies a single flat tariff rate per kWh across all appliances.
        Does not model slab billing, time-of-day tariffs, taxes, or fixed charges.

    Args:
        household_energy: Household energy summary dictionary from
            ``calculate_household_energy()``.
        rate_per_kwh: Flat tariff rate in INR per kWh.

    Returns:
        Dictionary containing ``appliance_count``, ``rate_per_kwh``,
        ``total_energy_kwh``, ``total_estimated_cost_inr``, ``appliances``,
        and ``data_source="simulated"``. Original input is never modified.
    """
    if not isinstance(household_energy, dict):
        raise TypeError("household_energy must be a dictionary.")

    required_keys = ("appliances", "data_source")
    missing = [key for key in required_keys if key not in household_energy]
    if missing:
        raise ValueError(
            f"Missing required household energy fields: {', '.join(missing)}"
        )

    if household_energy["data_source"] != EXPECTED_DATA_SOURCE:
        raise ValueError(
            f"data_source must be {EXPECTED_DATA_SOURCE!r}, got {household_energy['data_source']!r}."
        )

    appliance_records = household_energy["appliances"]
    if not isinstance(appliance_records, list):
        raise TypeError("household_energy['appliances'] must be a list.")

    rate = _validate_non_negative_number(rate_per_kwh, "rate_per_kwh")

    appliances = [
        calculate_appliance_cost(record, rate) for record in appliance_records
    ]
    total_energy_kwh = round(
        sum(item["energy_kwh"] for item in appliances),
        ENERGY_PRECISION,
    )
    total_estimated_cost_inr = round(
        sum(item["estimated_cost_inr"] for item in appliances),
        COST_PRECISION,
    )

    return {
        "appliance_count": len(appliances),
        "rate_per_kwh": rate,
        "total_energy_kwh": total_energy_kwh,
        "total_estimated_cost_inr": total_estimated_cost_inr,
        "appliances": appliances,
        "data_source": EXPECTED_DATA_SOURCE,
    }

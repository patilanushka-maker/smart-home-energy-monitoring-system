"""Simulated household appliance electricity consumption module.

All power ratings and generated readings in this module are illustrative,
software-simulated values. They do not represent measured specifications,
real electrical meters, or physical appliance telemetry.
"""

from datetime import datetime, timezone
import random
from typing import Any

DATA_SOURCE = "simulated"
VALID_STATUSES = ("ON", "OFF")

# Illustrative example power ratings (in watts) for common household appliances.
# These values are synthetic defaults for simulation only, not measured specs.
_DEFAULT_APPLIANCE_PROFILES: tuple[dict[str, Any], ...] = (
    {
        "appliance_id": "fan_01",
        "appliance_name": "Fan",
        "rated_power_w": 75.0,
        "status": "ON",
        "power_w": 0.0,
    },
    {
        "appliance_id": "tv_01",
        "appliance_name": "Television",
        "rated_power_w": 120.0,
        "status": "OFF",
        "power_w": 0.0,
    },
    {
        "appliance_id": "fridge_01",
        "appliance_name": "Refrigerator",
        "rated_power_w": 150.0,
        "status": "ON",
        "power_w": 0.0,
    },
    {
        "appliance_id": "ac_01",
        "appliance_name": "Air Conditioner",
        "rated_power_w": 1500.0,
        "status": "ON",
        "power_w": 0.0,
    },
    {
        "appliance_id": "washer_01",
        "appliance_name": "Washing Machine",
        "rated_power_w": 500.0,
        "status": "OFF",
        "power_w": 0.0,
    },
    {
        "appliance_id": "lights_01",
        "appliance_name": "Lights",
        "rated_power_w": 60.0,
        "status": "ON",
        "power_w": 0.0,
    },
    {
        "appliance_id": "laptop_01",
        "appliance_name": "Laptop",
        "rated_power_w": 65.0,
        "status": "ON",
        "power_w": 0.0,
    },
)


def get_default_appliance_profiles() -> list[dict[str, Any]]:
    """Return a fresh list of default simulated household appliance profiles."""
    return [dict(profile) for profile in _DEFAULT_APPLIANCE_PROFILES]


def validate_appliance_profile(appliance: dict[str, Any]) -> None:
    """Validate a single appliance profile dictionary before simulation.

    Raises:
        TypeError: If ``appliance`` is not a dictionary or field types are invalid.
        ValueError: If required keys are missing or values are out of range.
    """
    if not isinstance(appliance, dict):
        raise TypeError("Appliance profile must be a dictionary.")

    required_keys = ("appliance_id", "appliance_name", "rated_power_w", "status")
    missing_keys = [key for key in required_keys if key not in appliance]
    if missing_keys:
        raise ValueError(f"Missing required appliance keys: {', '.join(missing_keys)}")

    appliance_id = appliance["appliance_id"]
    if not isinstance(appliance_id, str) or not appliance_id.strip():
        raise ValueError("appliance_id must be a non-empty string.")

    appliance_name = appliance["appliance_name"]
    if not isinstance(appliance_name, str) or not appliance_name.strip():
        raise ValueError("appliance_name must be a non-empty string.")

    rated_power_w = appliance["rated_power_w"]
    if isinstance(rated_power_w, bool) or not isinstance(rated_power_w, (int, float)):
        raise TypeError("rated_power_w must be a numeric value.")
    if rated_power_w <= 0:
        raise ValueError("rated_power_w must be greater than 0.")

    status = appliance["status"]
    if status not in VALID_STATUSES:
        raise ValueError(f"status must be one of {VALID_STATUSES}, got {status!r}.")


def _resolve_timestamp(timestamp: datetime | None) -> datetime:
    """Return a timezone-aware datetime (UTC by default)."""
    if timestamp is None:
        return datetime.now(timezone.utc)
    if not isinstance(timestamp, datetime):
        raise TypeError("timestamp must be a datetime instance or None.")
    if timestamp.tzinfo is None or timestamp.utcoffset() is None:
        raise ValueError("timestamp must be timezone-aware.")
    return timestamp


def generate_appliance_reading(
    appliance: dict[str, Any],
    *,
    rng: random.Random | None = None,
    seed: int | None = None,
    timestamp: datetime | None = None,
) -> dict[str, Any]:
    """Generate a single simulated power reading for one appliance.

    Args:
        appliance: Appliance profile dictionary.
        rng: Optional ``random.Random`` instance for shared deterministic streams.
        seed: Optional random seed used when ``rng`` is not provided.
        timestamp: Optional timezone-aware datetime. Defaults to current UTC time.

    Returns:
        Dictionary containing the standardized simulated reading fields.
    """
    validate_appliance_profile(appliance)
    reading_time = _resolve_timestamp(timestamp)
    generator = rng if rng is not None else random.Random(seed)

    rated_power_w = round(float(appliance["rated_power_w"]), 2)
    status = appliance["status"]

    if status == "OFF":
        power_w = 0.0
    else:
        # Simulate realistic operating variation between 35% and 100% of rated power.
        load_factor = generator.uniform(0.35, 1.0)
        power_w = round(min(rated_power_w, max(0.0, rated_power_w * load_factor)), 2)

    return {
        "timestamp": reading_time.isoformat(),
        "appliance_id": appliance["appliance_id"],
        "appliance_name": appliance["appliance_name"],
        "rated_power_w": rated_power_w,
        "power_w": power_w,
        "status": status,
        "data_source": DATA_SOURCE,
    }


def generate_all_appliance_readings(
    appliances: list[dict[str, Any]] | None = None,
    *,
    seed: int | None = None,
    timestamp: datetime | None = None,
) -> list[dict[str, Any]]:
    """Generate simulated readings for all provided (or default) appliances."""
    profiles = (
        get_default_appliance_profiles() if appliances is None else appliances
    )
    reading_time = _resolve_timestamp(timestamp)
    generator = random.Random(seed)

    return [
        generate_appliance_reading(
            profile,
            rng=generator,
            timestamp=reading_time,
        )
        for profile in profiles
    ]


def generate_household_snapshot(
    appliances: list[dict[str, Any]] | None = None,
    *,
    seed: int | None = None,
    timestamp: datetime | None = None,
) -> dict[str, Any]:
    """Generate a complete household energy snapshot with basic power summary.

    Calculates only basic snapshot totals (rated power, current simulated power,
    and appliance ON/OFF counts). Energy (kWh), cost, and alert calculations
    belong to later phases.
    """
    snapshot_time = _resolve_timestamp(timestamp)
    readings = generate_all_appliance_readings(
        appliances=appliances,
        seed=seed,
        timestamp=snapshot_time,
    )

    total_rated_power_w = round(sum(r["rated_power_w"] for r in readings), 2)
    total_current_power_w = round(sum(r["power_w"] for r in readings), 2)
    appliance_count = len(readings)
    appliances_on = sum(1 for r in readings if r["status"] == "ON")
    appliances_off = sum(1 for r in readings if r["status"] == "OFF")

    return {
        "timestamp": snapshot_time.isoformat(),
        "data_source": DATA_SOURCE,
        "readings": readings,
        "summary": {
            "total_rated_power_w": total_rated_power_w,
            "total_current_power_w": total_current_power_w,
            "appliance_count": appliance_count,
            "appliances_on": appliances_on,
            "appliances_off": appliances_off,
        },
    }

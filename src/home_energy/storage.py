"""Local CSV storage, loading, and basic filtering for simulated energy readings.

All stored records are software-simulated readings, not real electricity meter
measurements. Files are written only when ``save_readings()`` or
``save_reading()`` is explicitly called — never during module import or startup.
"""

import csv
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from home_energy.validation import (
    REQUIRED_READING_FIELDS,
    readings_to_dataframe,
    validate_readings,
)

CSV_COLUMNS: tuple[str, ...] = REQUIRED_READING_FIELDS
DEFAULT_CSV_PATH: Path = Path("data") / "energy_readings.csv"


def _parse_tz_aware_datetime(value: str | datetime, field_name: str) -> datetime:
    """Parse a timezone-aware datetime or ISO-8601 string."""
    if isinstance(value, datetime):
        parsed = value
    elif isinstance(value, str) and value.strip():
        normalized = value[:-1] + "+00:00" if value.endswith("Z") else value
        try:
            parsed = datetime.fromisoformat(normalized)
        except ValueError as exc:
            raise ValueError(
                f"{field_name} is not a valid ISO-8601 datetime: {value!r}"
            ) from exc
    else:
        raise TypeError(
            f"{field_name} must be a timezone-aware datetime or ISO-8601 string."
        )

    if parsed.tzinfo is None or parsed.utcoffset() is None:
        raise ValueError(
            f"{field_name} must include timezone information: {value!r}"
        )
    return parsed


def save_readings(
    readings: list[dict[str, Any]],
    file_path: str | Path = DEFAULT_CSV_PATH,
) -> int:
    """Validate and append one or more simulated readings to a CSV file.

    Args:
        readings: List of reading dictionaries. Empty list is a safe no-op.
        file_path: Target CSV file path (defaults to ``data/energy_readings.csv``).

    Returns:
        Number of rows appended to the CSV file.

    Raises:
        TypeError: If ``readings`` is not a list.
        ValueError: If any reading fails Phase 3 validation (nothing is written).
    """
    validation_result = validate_readings(readings)
    if not validation_result["is_valid"]:
        details = "; ".join(
            f"index {err['index']}: {err['reason']}"
            for err in validation_result["errors"]
        )
        raise ValueError(f"Cannot save invalid readings to CSV: {details}")

    if not readings:
        return 0

    path = Path(file_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_header = not path.exists() or path.stat().st_size == 0

    with path.open(mode="a", encoding="utf-8", newline="") as csv_file:
        writer = csv.DictWriter(
            csv_file,
            fieldnames=list(CSV_COLUMNS),
            extrasaction="ignore",
        )
        if write_header:
            writer.writeheader()
        for reading in readings:
            writer.writerow({col: reading[col] for col in CSV_COLUMNS})

    return len(readings)


def save_reading(
    reading: dict[str, Any],
    file_path: str | Path = DEFAULT_CSV_PATH,
) -> int:
    """Validate and append a single simulated reading to a CSV file."""
    return save_readings([reading], file_path=file_path)


def _empty_readings_dataframe() -> pd.DataFrame:
    """Return an empty DataFrame with the exact CSV column schema."""
    return readings_to_dataframe([])


def load_readings(file_path: str | Path = DEFAULT_CSV_PATH) -> pd.DataFrame:
    """Load and validate simulated readings from a CSV file into a DataFrame.

    Args:
        file_path: Source CSV file path (defaults to ``data/energy_readings.csv``).

    Returns:
        Pandas DataFrame with ``CSV_COLUMNS`` in exact order and numeric
        ``rated_power_w`` and ``power_w`` columns. Returns an empty DataFrame
        with those columns if the file does not exist or has no records.

    Raises:
        ValueError: If the CSV header is malformed or any row fails validation.
    """
    path = Path(file_path)
    if not path.exists() or path.stat().st_size == 0:
        return _empty_readings_dataframe()

    records: list[dict[str, Any]] = []
    with path.open(mode="r", encoding="utf-8", newline="") as csv_file:
        reader = csv.DictReader(csv_file)
        if reader.fieldnames is None:
            return _empty_readings_dataframe()

        if list(reader.fieldnames) != list(CSV_COLUMNS):
            raise ValueError(
                f"Malformed CSV header: expected {list(CSV_COLUMNS)}, "
                f"got {list(reader.fieldnames)}."
            )

        for line_number, row in enumerate(reader, start=2):
            if None in row or any(row[col] is None for col in CSV_COLUMNS):
                raise ValueError(
                    f"Malformed CSV row at line {line_number}: unexpected column count."
                )

            try:
                rated_power_w = float(row["rated_power_w"])
                power_w = float(row["power_w"])
            except ValueError as exc:
                raise ValueError(
                    f"Invalid numeric power value at CSV line {line_number}."
                ) from exc

            records.append(
                {
                    "timestamp": row["timestamp"],
                    "appliance_id": row["appliance_id"],
                    "appliance_name": row["appliance_name"],
                    "rated_power_w": rated_power_w,
                    "power_w": power_w,
                    "status": row["status"],
                    "data_source": row["data_source"],
                }
            )

    if not records:
        return _empty_readings_dataframe()

    return readings_to_dataframe(records)


def filter_readings(
    df: pd.DataFrame,
    *,
    appliance_id: str | None = None,
    start_time: str | datetime | None = None,
    end_time: str | datetime | None = None,
) -> pd.DataFrame:
    """Filter a loaded readings DataFrame by appliance_id and/or timestamp range.

    Boundaries ``start_time`` and ``end_time`` are inclusive and must be
    timezone-aware. Returns a new DataFrame copy without modifying ``df``.
    """
    if not isinstance(df, pd.DataFrame):
        raise TypeError("df must be a Pandas DataFrame.")

    missing_cols = [col for col in CSV_COLUMNS if col not in df.columns]
    if missing_cols:
        raise ValueError(
            f"DataFrame is missing required columns: {', '.join(missing_cols)}"
        )

    if appliance_id is not None:
        if not isinstance(appliance_id, str) or not appliance_id.strip():
            raise ValueError("appliance_id filter must be a non-empty string.")

    start_dt = (
        _parse_tz_aware_datetime(start_time, "start_time")
        if start_time is not None
        else None
    )
    end_dt = (
        _parse_tz_aware_datetime(end_time, "end_time")
        if end_time is not None
        else None
    )
    if start_dt is not None and end_dt is not None and start_dt > end_dt:
        raise ValueError("start_time cannot be later than end_time.")

    filtered = df[list(CSV_COLUMNS)].copy()
    if filtered.empty:
        return filtered

    mask = pd.Series(True, index=filtered.index)

    if appliance_id is not None:
        mask &= filtered["appliance_id"] == appliance_id

    if start_dt is not None or end_dt is not None:
        parsed_times = filtered["timestamp"].map(
            lambda ts: _parse_tz_aware_datetime(ts, "timestamp")
        )
        if start_dt is not None:
            mask &= parsed_times >= start_dt
        if end_dt is not None:
            mask &= parsed_times <= end_dt

    return filtered.loc[mask].reset_index(drop=True).copy()

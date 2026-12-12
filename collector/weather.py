"""Open-Meteo hourly weather adapter (coordinates are user-configured)."""

from __future__ import annotations

from datetime import date, datetime, timezone
from typing import Any
from urllib.parse import urlencode

from collector.http import request_json


def _utc_time(value: str) -> datetime:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        # API calls below explicitly request timezone=UTC.
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def normalize_weather_response(
    payload: dict[str, Any],
    *,
    location_id: str,
    location_label: str,
    data_kind: str,
    source_model: str,
) -> list[dict[str, Any]]:
    """Normalize hourly arrays; absent source variables remain null, never zero."""
    if data_kind not in {"historical_reanalysis", "forecast"}:
        raise ValueError("data_kind must be historical_reanalysis or forecast")
    hourly = payload.get("hourly")
    if not isinstance(hourly, dict) or not isinstance(hourly.get("time"), list):
        raise ValueError("Weather response is missing hourly timestamps")
    timestamps = hourly["time"]
    fields = {
        "temperature_c": "temperature_2m",
        "precipitation_probability": "precipitation_probability",
        "precipitation_mm": "precipitation",
        "weather_code": "weather_code",
    }
    for field in fields.values():
        if field in hourly and len(hourly[field]) != len(timestamps):
            raise ValueError(f"Weather response field {field} has mismatched lengths")

    rows = []
    for index, timestamp in enumerate(timestamps):
        observed_at = _utc_time(timestamp).isoformat()
        row = {
            "source": "weather",
            "source_record_id": f"weather:{location_id}:{observed_at}",
            "event_type": "weather_hourly",
            "occurred_at_utc": observed_at,
            "timestamp_precision": "hour",
            "source_timezone": "UTC",
            "location_id": location_id,
            "location_label": location_label,
            "temperature_c": None,
            "precipitation_probability": None,
            "precipitation_mm": None,
            "weather_code": None,
            "data_kind": data_kind,
            "source_model": source_model,
        }
        for column, source_key in fields.items():
            values = hourly.get(source_key)
            if values is not None:
                row[column] = values[index]
        rows.append(row)
    return rows


def _validate_coordinates(latitude: float, longitude: float) -> None:
    if not -90 <= float(latitude) <= 90:
        raise ValueError("latitude must be between -90 and 90")
    if not -180 <= float(longitude) <= 180:
        raise ValueError("longitude must be between -180 and 180")


def fetch_historical_weather(
    latitude: float,
    longitude: float,
    start_date: date,
    end_date: date,
    *,
    location_id: str,
    location_label: str,
    opener: Any = None,
    sleep: Any = None,
) -> list[dict[str, Any]]:
    """Fetch historical hourly reanalysis; it is contextual model data, not observation."""
    _validate_coordinates(latitude, longitude)
    if start_date > end_date:
        raise ValueError("start_date must not be after end_date")
    query = urlencode(
        {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "start_date": start_date.isoformat(),
            "end_date": end_date.isoformat(),
            "hourly": "temperature_2m,precipitation,weather_code",
            "timezone": "UTC",
            "timeformat": "iso8601",
            "models": "era5_land",
        }
    )
    optional = {}
    if opener is not None:
        optional["opener"] = opener
    if sleep is not None:
        optional["sleep"] = sleep
    payload = request_json(
        f"https://archive-api.open-meteo.com/v1/archive?{query}", timeout=20, **optional
    )
    return normalize_weather_response(
        payload,
        location_id=location_id,
        location_label=location_label,
        data_kind="historical_reanalysis",
        source_model="ERA5-Land",
    )


def fetch_forecast_weather(
    latitude: float,
    longitude: float,
    *,
    location_id: str,
    location_label: str,
    forecast_days: int = 7,
    opener: Any = None,
    sleep: Any = None,
) -> list[dict[str, Any]]:
    """Fetch hourly forecast context with probability and amount when provided."""
    _validate_coordinates(latitude, longitude)
    if not 1 <= forecast_days <= 16:
        raise ValueError("forecast_days must be between 1 and 16")
    query = urlencode(
        {
            "latitude": float(latitude),
            "longitude": float(longitude),
            "hourly": "temperature_2m,precipitation_probability,precipitation,weather_code",
            "timezone": "UTC",
            "timeformat": "iso8601",
            "forecast_days": forecast_days,
        }
    )
    optional = {}
    if opener is not None:
        optional["opener"] = opener
    if sleep is not None:
        optional["sleep"] = sleep
    payload = request_json(
        f"https://api.open-meteo.com/v1/forecast?{query}", timeout=20, **optional
    )
    return normalize_weather_response(
        payload,
        location_id=location_id,
        location_label=location_label,
        data_kind="forecast",
        source_model="Open-Meteo forecast",
    )

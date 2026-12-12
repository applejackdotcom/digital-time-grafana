"""Split an import interval by date-effective locations without inventing coordinates."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any


UTC = timezone.utc


def _as_utc(value: Any) -> datetime:
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime) or value.tzinfo is None:
        raise ValueError("Location period timestamps must be timezone-aware")
    return value.astimezone(UTC)


def partition_location_periods(
    start_utc: datetime,
    end_utc: datetime,
    periods: list[dict[str, Any]],
    *,
    default_location: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    """Return non-overlapping location segments; uncovered gaps stay absent without a default."""
    start_utc, end_utc = _as_utc(start_utc), _as_utc(end_utc)
    if start_utc >= end_utc:
        raise ValueError("Location range start must be before end")
    normalized = []
    for period in periods:
        period_start = _as_utc(period["starts_at_utc"])
        period_end = _as_utc(period["ends_at_utc"]) if period.get("ends_at_utc") else None
        if period_end and period_start >= period_end:
            raise ValueError("Location period start must be before end")
        if period_end and period_end <= start_utc or period_start >= end_utc:
            continue
        normalized.append((period_start, period_end, period))
    normalized.sort(key=lambda item: item[0])
    previous_end = None
    for index, (period_start, period_end, _) in enumerate(normalized):
        if previous_end is None and index > 0:
            raise ValueError("An open-ended location period cannot precede another period")
        if previous_end and period_start < previous_end:
            raise ValueError("Location periods overlap")
        previous_end = period_end

    segments = []
    cursor = start_utc

    def add_segment(location: dict[str, Any], segment_start: datetime, segment_end: datetime) -> None:
        if segment_start < segment_end:
            segments.append(
                {
                    "location_id": location["location_id"],
                    "label": location["label"],
                    "latitude": float(location["latitude"]),
                    "longitude": float(location["longitude"]),
                    "start_utc": segment_start,
                    "end_utc": segment_end,
                }
            )

    for period_start, period_end, location in normalized:
        clipped_start = max(period_start, start_utc)
        clipped_end = min(period_end or end_utc, end_utc)
        if cursor < clipped_start and default_location is not None:
            add_segment(default_location, cursor, clipped_start)
        if clipped_start < clipped_end:
            add_segment(location, clipped_start, clipped_end)
            cursor = max(cursor, clipped_end)
    if cursor < end_utc and default_location is not None:
        add_segment(default_location, cursor, end_utc)
    return segments

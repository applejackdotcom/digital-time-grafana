"""Timezone-aware inclusive local-date range helpers."""

from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo


UTC = timezone.utc


def local_date_bounds_utc(
    start_date: str,
    end_date: str,
    timezone_name: str = "Europe/Istanbul",
) -> tuple[datetime, datetime]:
    """Convert inclusive local dates to a half-open UTC interval."""
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if start > end:
        raise ValueError("start_date must not be after end_date")
    zone = ZoneInfo(timezone_name)
    start_local = datetime.combine(start, time.min, zone)
    end_local = datetime.combine(end + timedelta(days=1), time.min, zone)
    return start_local.astimezone(UTC), end_local.astimezone(UTC)

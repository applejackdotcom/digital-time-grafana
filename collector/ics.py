"""Small, privacy-minimizing ICS reader for course schedule data.

Only course labels and occurrence boundaries leave this module. Event
descriptions, locations, attendees, and organizer metadata are discarded.
"""

from __future__ import annotations

from datetime import date, datetime, time, timedelta, timezone
import re
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError


UTC = timezone.utc
DEFAULT_TIMEZONE = "Europe/Istanbul"
_DAY_CODES = {"MO": 0, "TU": 1, "WE": 2, "TH": 3, "FR": 4, "SA": 5, "SU": 6}


def _unfold(text: str) -> list[str]:
    lines: list[str] = []
    for line in text.replace("\r\n", "\n").replace("\r", "\n").split("\n"):
        if line.startswith((" ", "\t")) and lines:
            lines[-1] += line[1:]
        else:
            lines.append(line)
    return lines


def _parse_property(line: str) -> tuple[str, dict[str, str], str] | None:
    if ":" not in line:
        return None
    left, value = line.split(":", 1)
    parts = left.split(";")
    key = parts[0].upper()
    params: dict[str, str] = {}
    for part in parts[1:]:
        if "=" in part:
            name, item = part.split("=", 1)
            params[name.upper()] = item.strip('"')
    return key, params, value


def _ical_text(value: str) -> str:
    return (
        value.replace("\\N", " ")
        .replace("\\n", " ")
        .replace("\\,", ",")
        .replace("\\;", ";")
        .replace("\\\\", "\\")
        .strip()
    )


def _parse_datetime(value: str, params: dict[str, str], default_tz: ZoneInfo) -> datetime:
    if params.get("VALUE", "").upper() == "DATE" or re.fullmatch(r"\d{8}", value):
        parsed_date = datetime.strptime(value, "%Y%m%d").date()
        return datetime.combine(parsed_date, time.min, default_tz)
    fmt = "%Y%m%dT%H%M%S" if len(value.rstrip("Z")) == 15 else "%Y%m%dT%H%M"
    normalized = value.rstrip("Z")
    parsed = datetime.strptime(normalized, fmt)
    if value.endswith("Z"):
        return parsed.replace(tzinfo=UTC)
    tz_name = params.get("TZID", default_tz.key)
    try:
        return parsed.replace(tzinfo=ZoneInfo(tz_name))
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Unknown calendar timezone: {tz_name}") from exc


def _events(text: str) -> list[dict[str, Any]]:
    events: list[dict[str, Any]] = []
    current: dict[str, Any] | None = None
    for line in _unfold(text):
        prop = _parse_property(line)
        if not prop:
            continue
        key, params, value = prop
        if key == "BEGIN" and value.upper() == "VEVENT":
            current = {"EXDATE": []}
            continue
        if key == "END" and value.upper() == "VEVENT":
            if current is not None:
                events.append(current)
            current = None
            continue
        if current is None:
            continue
        if key == "EXDATE":
            current["EXDATE"].extend((params, item) for item in value.split(","))
        elif key in {"UID", "SUMMARY", "DTSTART", "DTEND", "RRULE"}:
            current[key] = (params, value)
    return events


def _rule_values(rule: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for part in rule.split(";"):
        if "=" in part:
            key, value = part.split("=", 1)
            values[key.upper()] = value
    return values


def _occurrences(event: dict[str, Any], start_utc: datetime, end_utc: datetime, default_tz: ZoneInfo):
    start_params, start_value = event["DTSTART"]
    end_params, end_value = event["DTEND"]
    dtstart = _parse_datetime(start_value, start_params, default_tz)
    dtend = _parse_datetime(end_value, end_params, default_tz)
    duration = dtend - dtstart
    if duration <= timedelta(0):
        return

    excluded = {
        _parse_datetime(value, params, default_tz).astimezone(UTC)
        for params, value in event.get("EXDATE", [])
    }
    rule = _rule_values(event["RRULE"][1]) if "RRULE" in event else {}
    frequency = rule.get("FREQ")
    if rule and frequency not in {"DAILY", "WEEKLY"}:
        raise ValueError(f"Unsupported recurrence frequency: {frequency}")
    interval = max(1, int(rule.get("INTERVAL", "1")))
    count_limit = int(rule["COUNT"]) if "COUNT" in rule else None
    byday = rule.get("BYDAY")
    weekdays = {_DAY_CODES[item[-2:]] for item in byday.split(",")} if byday else {dtstart.weekday()}
    until = _parse_datetime(rule["UNTIL"], {}, default_tz).astimezone(UTC) if "UNTIL" in rule else None

    local_start = start_utc.astimezone(dtstart.tzinfo).date()
    local_end = end_utc.astimezone(dtstart.tzinfo).date() + timedelta(days=1)
    current_date = min(dtstart.date(), local_start)
    candidates_seen = 0
    week_anchor = dtstart.date() - timedelta(days=dtstart.weekday())
    while current_date < local_end:
        if current_date >= dtstart.date():
            day_offset = (current_date - dtstart.date()).days
            if frequency == "WEEKLY":
                week_index = (current_date - week_anchor).days // 7
                matches = week_index % interval == 0 and current_date.weekday() in weekdays
            elif frequency == "DAILY":
                matches = day_offset % interval == 0 and current_date.weekday() in weekdays
            else:
                matches = current_date == dtstart.date()
            if matches:
                occurrence = datetime.combine(current_date, dtstart.timetz().replace(tzinfo=None), dtstart.tzinfo)
                occurrence_utc = occurrence.astimezone(UTC)
                if until and occurrence_utc > until:
                    break
                candidates_seen += 1
                if count_limit is None or candidates_seen <= count_limit:
                    occurrence_end = occurrence + duration
                    if occurrence_utc not in excluded and occurrence_utc < end_utc and occurrence_end.astimezone(UTC) > start_utc:
                        yield occurrence, occurrence_end
                if count_limit is not None and candidates_seen >= count_limit:
                    break
        current_date += timedelta(days=1)


def parse_calendar(
    text: str,
    start_utc: datetime,
    end_utc: datetime,
    default_timezone: str = DEFAULT_TIMEZONE,
) -> list[dict[str, Any]]:
    """Expand ICS events into normalized UTC intervals for the requested range."""
    if start_utc.tzinfo is None or end_utc.tzinfo is None:
        raise ValueError("The import range must use timezone-aware datetimes")
    start_utc = start_utc.astimezone(UTC)
    end_utc = end_utc.astimezone(UTC)
    if start_utc >= end_utc:
        raise ValueError("The import range start must be before its end")
    default_tz = ZoneInfo(default_timezone)
    rows: list[dict[str, Any]] = []
    for event in _events(text):
        if "DTSTART" not in event or "DTEND" not in event or "UID" not in event:
            continue
        uid = event["UID"][1]
        label = _ical_text(event.get("SUMMARY", ({}, ""))[1]) or "Ders"
        for start, end in _occurrences(event, start_utc, end_utc, default_tz):
            start_iso = start.astimezone(UTC).isoformat()
            rows.append(
                {
                    "source": "calendar_ics",
                    "source_record_id": f"{uid}:{start_iso}",
                    "course_label": label,
                    "start_utc": start_iso,
                    "end_utc": end.astimezone(UTC).isoformat(),
                    "timestamp_precision": "interval",
                }
            )
    return sorted(rows, key=lambda row: row["start_utc"])


def read_calendar_file(path: str, start_utc: datetime, end_utc: datetime) -> list[dict[str, Any]]:
    with open(path, "r", encoding="utf-8-sig") as stream:
        return parse_calendar(stream.read(), start_utc=start_utc, end_utc=end_utc)


def normalize_calendar_occurrences(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Map parsed intervals into the canonical event shape without retaining raw fields."""
    normalized = []
    for row in rows:
        start = datetime.fromisoformat(row["start_utc"])
        end = datetime.fromisoformat(row["end_utc"])
        normalized.append(
            {
                **row,
                "event_type": "class",
                "occurred_at_utc": start.isoformat(),
                "source_method": "export",
                "source_timezone": DEFAULT_TIMEZONE,
                "duration_seconds": int((end - start).total_seconds()),
            }
        )
    return normalized

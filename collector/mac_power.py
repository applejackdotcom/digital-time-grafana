"""Conservative parser for macOS pmset power-state logs."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import hashlib
import re
from typing import Any


UTC = timezone.utc
_POWER_EVENT = re.compile(
    r"^\s*(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2} [+-]\d{4})\s+(Sleep|Wake|DarkWake)\b"
)
_SLEEP_STATE = re.compile(r"\bEntering Sleep state\b")
_EXPLICIT_DURATION = re.compile(r"\b(\d+)\s+(secs?|seconds?|mins?|minutes?|hrs?|hours?)\s*$", re.IGNORECASE)


def _utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def parse_pmset_power_log(text: str) -> dict[str, Any]:
    """Parse actual Sleep states and their logged durations; ignore DarkWake attempts.

    `pmset -g log` includes state durations at the end of each transition row.
    A row labelled `Sleep` can also say it entered a DarkWake state, so the
    event label alone is not enough to identify time asleep.
    """
    events: list[tuple[datetime, str]] = []
    records_by_id: dict[str, dict[str, Any]] = {}
    conflicting_ids: set[str] = set()
    for line in text.splitlines():
        match = _POWER_EVENT.match(line)
        if not match:
            continue
        try:
            source_timestamp = datetime.strptime(match.group(1), "%Y-%m-%d %H:%M:%S %z")
            timestamp = source_timestamp.astimezone(UTC)
        except ValueError:
            continue
        events.append((timestamp, match.group(2)))
        if match.group(2) != "Sleep" or not _SLEEP_STATE.search(line):
            continue
        duration_match = _EXPLICIT_DURATION.search(line.rstrip())
        if not duration_match:
            continue
        magnitude = int(duration_match.group(1))
        unit = duration_match.group(2).lower()
        multiplier = 3600 if unit.startswith(("hr", "hour")) else 60 if unit.startswith(("min",)) else 1
        duration = magnitude * multiplier
        if duration <= 0:
            continue
        end = timestamp + timedelta(seconds=duration)
        identity = hashlib.sha256(_utc_iso(timestamp).encode("utf-8")).hexdigest()
        record_id = "mac-sleep:" + identity
        record = {
            "source": "mac_power",
            "source_record_id": record_id,
            "event_type": "system_sleep",
            "occurred_at_utc": _utc_iso(timestamp),
            "timestamp_precision": "interval",
            "source_timezone": source_timestamp.strftime("%z") or "UTC",
            "source_method": "local_log_explicit_duration",
            "operating_system": "macOS",
            "start_utc": _utc_iso(timestamp),
            "end_utc": _utc_iso(end),
            "duration_seconds": duration,
        }
        existing = records_by_id.get(record_id)
        if existing and existing != record:
            conflicting_ids.add(record_id)
        else:
            records_by_id[record_id] = record

    records = [record for record_id, record in records_by_id.items() if record_id not in conflicting_ids]
    records.sort(key=lambda record: record["start_utc"])

    coverage_start = _utc_iso(min((timestamp for timestamp, _ in events), default=None)) if events else None
    coverage_end = _utc_iso(max((timestamp for timestamp, _ in events), default=None)) if events else None
    return {
        "records": records,
        "coverage_start_utc": coverage_start,
        "coverage_end_utc": coverage_end,
        # pmset's diagnostic history does not promise a complete retention window.
        "complete_coverage": False,
    }

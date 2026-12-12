"""Allow-listed normalizers for metadata-only AI and screen-time imports."""

from __future__ import annotations

from datetime import date, datetime, time, timezone
from decimal import Decimal, InvalidOperation
import hashlib
import json
import re
from typing import Any
from zoneinfo import ZoneInfo


UTC = timezone.utc
ISTANBUL = ZoneInfo("Europe/Istanbul")
_SOURCE_METHODS = {"api", "export", "manual", "local_log"}


def _parse_time(value: str, *, is_day: bool = False) -> tuple[datetime, str]:
    if is_day:
        parsed_day = date.fromisoformat(value)
        return datetime.combine(parsed_day, time.min, ISTANBUL).astimezone(UTC), "day"
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone; use date for day-only data")
    precision = "second" if parsed.second or parsed.microsecond else "minute"
    return parsed.astimezone(UTC), precision


def _source_timezone(value: str, *, is_day: bool = False) -> str:
    if is_day:
        return "Europe/Istanbul"
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("Timestamp must include a timezone; use date for day-only data")
    return parsed.tzname() or "UTC"


def _token_count(record: dict[str, Any], field: str) -> int | None:
    value = record.get(field)
    if value is None or value == "":
        return None
    if isinstance(value, bool) or int(value) != float(value) or int(value) < 0:
        raise ValueError(f"{field} must be a non-negative integer or null")
    return int(value)


def _source_method(value: str) -> str:
    if value not in _SOURCE_METHODS:
        raise ValueError(f"source_method must be one of {sorted(_SOURCE_METHODS)}")
    return value


def _stable_id(prefix: str, explicit_id: Any, fields: dict[str, Any]) -> str:
    if explicit_id:
        return f"{prefix}:{explicit_id}"
    payload = json.dumps(fields, sort_keys=True, separators=(",", ":"), default=str)
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()
    return f"{prefix}:{digest}"


def normalize_ai_usage(
    record: dict[str, Any], provider: str, source_method: str
) -> dict[str, Any]:
    """Normalize usage metadata without retaining prompts, responses, or raw rows."""
    method = _source_method(source_method)
    model = record.get("model") or None
    if record.get("timestamp"):
        timestamp = str(record["timestamp"])
        occurred, precision = _parse_time(timestamp)
        source_timezone = _source_timezone(timestamp)
    elif record.get("date"):
        day = str(record["date"])
        occurred, precision = _parse_time(day, is_day=True)
        source_timezone = _source_timezone(day, is_day=True)
    else:
        raise ValueError("AI usage row requires timestamp or date")

    input_tokens = _token_count(record, "input_tokens")
    output_tokens = _token_count(record, "output_tokens")
    total_tokens = _token_count(record, "total_tokens")
    if total_tokens is None and input_tokens is not None and output_tokens is not None:
        total_tokens = input_tokens + output_tokens

    cost = record.get("cost")
    cost_amount = None
    if cost not in (None, ""):
        try:
            cost_amount = str(Decimal(str(cost)))
        except InvalidOperation as exc:
            raise ValueError("cost must be a decimal amount or null") from exc
        if Decimal(cost_amount) < 0:
            raise ValueError("cost must not be negative")

    credits = record.get("credits_used")
    if credits not in (None, ""):
        try:
            credits = str(Decimal(str(credits)))
        except InvalidOperation as exc:
            raise ValueError("credits_used must be a decimal amount or null") from exc
        if Decimal(credits) < 0:
            raise ValueError("credits_used must not be negative")

    identity_fields = {
        "provider": provider,
        "model": model,
        "occurred_at_utc": occurred.isoformat(),
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "cost": cost_amount,
        "credits_used": credits,
    }
    return {
        "source": "ai_usage",
        "source_record_id": _stable_id("ai", record.get("id"), identity_fields),
        "event_type": "ai_usage",
        "occurred_at_utc": occurred.isoformat(),
        "timestamp_precision": precision,
        "source_timezone": source_timezone,
        "provider": provider,
        "model": model,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "total_tokens": total_tokens,
        "cost_amount": cost_amount,
        "cost_currency": record.get("cost_currency") or ("USD" if cost_amount is not None else None),
        "credits_used": credits,
        "credit_unit": record.get("credit_unit") or ("credit" if credits is not None else None),
        "source_method": method,
    }


def normalize_screen_time(record: dict[str, Any], source_method: str) -> dict[str, Any]:
    """Normalize app usage; day totals stay day-level if boundaries are unavailable."""
    method = _source_method(source_method)
    if not record.get("date") or not record.get("application"):
        raise ValueError("Screen-time row requires date and application")
    occurred, precision = _parse_time(str(record["date"]), is_day=True)
    start_utc = end_utc = None
    if record.get("start") and record.get("end"):
        start, _ = _parse_time(str(record["start"]))
        end, _ = _parse_time(str(record["end"]))
        if start >= end:
            raise ValueError("Screen-time start must be earlier than end")
        start_utc, end_utc = start.isoformat(), end.isoformat()
        precision = "interval"

    duration = record.get("duration_seconds")
    if duration not in (None, ""):
        if isinstance(duration, bool) or int(duration) != float(duration) or int(duration) < 0:
            raise ValueError("duration_seconds must be a non-negative integer or null")
        duration = int(duration)
    else:
        duration = None

    identity_fields = {
        "date": str(record["date"]),
        "application": str(record["application"]),
        "operating_system": record.get("operating_system"),
        "duration_seconds": duration,
        "start_utc": start_utc,
        "end_utc": end_utc,
    }
    return {
        "source": "screen_time",
        "source_record_id": _stable_id("screen", record.get("id"), identity_fields),
        "event_type": "app_usage",
        "occurred_at_utc": occurred.isoformat(),
        "timestamp_precision": precision,
        "source_timezone": "Europe/Istanbul",
        "application_name": str(record["application"]),
        "app_category": record.get("category") or "uncategorized",
        "operating_system": record.get("operating_system") or None,
        "start_utc": start_utc,
        "end_utc": end_utc,
        "duration_seconds": duration,
        "source_method": method,
    }

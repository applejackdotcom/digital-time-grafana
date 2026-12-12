"""OpenRouter Analytics API wrapper; metrics are discovered at runtime."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from collector.http import request_json


_BASE_URL = "https://openrouter.ai/api/v1/analytics"
_QUERY_KEYS = {
    "metrics",
    "dimensions",
    "filters",
    "granularity",
    "group_limit",
    "limit",
    "order_by",
    "time_range",
}


def _headers(management_key: str) -> dict[str, str]:
    if not management_key:
        raise ValueError("OpenRouter management key is required")
    return {"Authorization": f"Bearer {management_key}"}


def fetch_analytics_meta(
    management_key: str, *, opener: Any = None, sleep: Any = None
) -> dict[str, Any]:
    """Discover allowed metrics and dimensions before choosing a query."""
    optional = {}
    if opener is not None:
        optional["opener"] = opener
    if sleep is not None:
        optional["sleep"] = sleep
    return request_json(
        f"{_BASE_URL}/meta", headers=_headers(management_key), timeout=20, **optional
    )


def _validate_time_range(query: dict[str, Any]) -> None:
    time_range = query.get("time_range")
    if not time_range:
        return
    if not isinstance(time_range, dict) or not {"start", "end"} <= time_range.keys():
        raise ValueError("time_range requires start and end")
    parsed = []
    for key in ("start", "end"):
        value = time_range[key]
        dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if dt.tzinfo is None or dt.utcoffset().total_seconds() != 0 or not value[17:19].isdigit():
            raise ValueError("OpenRouter time_range must use UTC timestamps with seconds")
        parsed.append(dt)
    if parsed[0] >= parsed[1]:
        raise ValueError("OpenRouter time_range start must be before end")


def query_analytics(
    management_key: str,
    query: dict[str, Any],
    *,
    opener: Any = None,
    sleep: Any = None,
) -> dict[str, Any]:
    """Run an explicitly configured analytics query; no prompts are requested."""
    headers = _headers(management_key)
    if not isinstance(query, dict) or set(query) - _QUERY_KEYS:
        raise ValueError("OpenRouter query contains unsupported fields")
    metrics = query.get("metrics")
    if not isinstance(metrics, list) or not metrics or not all(isinstance(item, str) for item in metrics):
        raise ValueError("OpenRouter query requires a non-empty metrics list")
    _validate_time_range(query)
    optional = {}
    if opener is not None:
        optional["opener"] = opener
    if sleep is not None:
        optional["sleep"] = sleep
    return request_json(
        f"{_BASE_URL}/query",
        method="POST",
        headers=headers,
        body=query,
        timeout=30,
        **optional,
    )

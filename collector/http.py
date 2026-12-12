"""Small JSON HTTP client with timeouts and bounded retry/backoff."""

from __future__ import annotations

import json
import time
from typing import Any, Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def request_json(
    url: str,
    *,
    method: str = "GET",
    headers: dict[str, str] | None = None,
    body: dict[str, Any] | None = None,
    timeout: float = 15,
    max_attempts: int = 3,
    retry_floor_seconds: float = 0.5,
    opener: Callable[..., Any] = urlopen,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """Request JSON without printing or returning credentials from headers."""
    encoded_body = json.dumps(body).encode("utf-8") if body is not None else None
    request_headers = {"Accept": "application/json", "User-Agent": "digital-time-mvp/0.1"}
    request_headers.update(headers or {})
    if encoded_body is not None:
        request_headers.setdefault("Content-Type", "application/json")
    request = Request(url, data=encoded_body, headers=request_headers, method=method)

    if retry_floor_seconds < 0:
        raise ValueError("retry_floor_seconds must not be negative")
    for attempt in range(max_attempts):
        retry_delay = min(max(retry_floor_seconds, 0.5 * (2**attempt)), 30)
        try:
            with opener(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                headers = exc.headers or {}
                rate_limited = exc.code == 403 and headers.get("X-RateLimit-Remaining") == "0"
                if exc.code == 429 or exc.code >= 500 or rate_limited:
                    retry_after = headers.get("Retry-After")
                    if retry_after and retry_after.isdigit():
                        retry_delay = min(max(float(retry_after), retry_floor_seconds), 30)
                    if attempt + 1 < max_attempts:
                        sleep(retry_delay)
                        continue
                raise RuntimeError(f"JSON request failed with HTTP {exc.code}") from None
            finally:
                exc.close()
        except URLError as exc:
            if attempt + 1 < max_attempts:
                sleep(retry_delay)
                continue
            raise RuntimeError(f"JSON request failed: {exc.reason}") from None
    raise RuntimeError("JSON request exhausted retry attempts")


def request_form_json(
    url: str,
    fields: dict[str, str],
    *,
    headers: dict[str, str] | None = None,
    timeout: float = 15,
    max_attempts: int = 3,
    opener: Callable[..., Any] = urlopen,
    sleep: Callable[[float], None] = time.sleep,
) -> Any:
    """POST URL-encoded form fields and return JSON without exposing the body."""
    request_headers = {"Accept": "application/json", "User-Agent": "digital-time-mvp/0.2"}
    request_headers.update(headers or {})
    request_headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
    request = Request(url, data=urlencode(fields).encode("utf-8"), headers=request_headers, method="POST")
    for attempt in range(max_attempts):
        retry_delay = min(0.5 * (2**attempt), 30)
        try:
            with opener(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            try:
                if exc.code == 429 or exc.code >= 500:
                    retry_after = (exc.headers or {}).get("Retry-After")
                    if retry_after and retry_after.isdigit():
                        retry_delay = min(float(retry_after), 30)
                    if attempt + 1 < max_attempts:
                        sleep(retry_delay)
                        continue
                raise RuntimeError(f"Form request failed with HTTP {exc.code}") from None
            finally:
                exc.close()
        except URLError as exc:
            if attempt + 1 < max_attempts:
                sleep(retry_delay)
                continue
            raise RuntimeError(f"Form request failed: {exc.reason}") from None
    raise RuntimeError("Form request exhausted retry attempts")

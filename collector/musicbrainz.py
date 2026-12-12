"""MusicBrainz genre lookup with exact-name matching and conservative fallbacks."""

from __future__ import annotations

from typing import Any, Callable
from urllib.parse import urlencode
import time

from collector.http import request_json


API_ROOT = "https://musicbrainz.org/ws/2"
USER_AGENT = "digital-time-mvp/0.2 (https://github.com/example-user)"
_LAST_REQUEST_AT: float | None = None


def _request_musicbrainz(url: str, *, headers: dict[str, str]) -> Any:
    return request_json(url, headers=headers, retry_floor_seconds=1.0)


def _limited_request(
    requester: Callable[..., Any], url: str, headers: dict[str, str], sleep: Callable[[float], None]
) -> Any:
    global _LAST_REQUEST_AT
    now = time.monotonic()
    if _LAST_REQUEST_AT is not None:
        delay = max(0.0, 1.0 - (now - _LAST_REQUEST_AT))
        if delay:
            sleep(delay)
    _LAST_REQUEST_AT = time.monotonic()
    return requester(url, headers=headers)


def lookup_artist_genres(
    artist_name: str,
    *,
    requester: Callable[..., Any] = _request_musicbrainz,
    sleep: Callable[[float], None] = time.sleep,
) -> dict[str, Any]:
    """Return community genre labels only for a single exact artist-name match."""
    if not artist_name or not artist_name.strip():
        raise ValueError("Artist name is required for MusicBrainz lookup")
    headers = {"User-Agent": USER_AGENT}
    search = _limited_request(
        requester,
        API_ROOT + "/artist?" + urlencode({"query": f'artist:"{artist_name.strip()}"', "fmt": "json", "limit": 25}),
        headers,
        sleep,
    )
    artists = search.get("artists", []) if isinstance(search, dict) else []
    total_count = search.get("count") if isinstance(search, dict) else None
    truncated = isinstance(total_count, int) and total_count > len(artists)
    exact = [
        item for item in artists
        if isinstance(item, dict)
        and isinstance(item.get("name"), str)
        and item["name"].casefold() == artist_name.strip().casefold()
        and isinstance(item.get("id"), str)
    ]
    if truncated:
        return {"match_status": "ambiguous", "musicbrainz_artist_id": None, "genres": []}
    if not exact:
        return {"match_status": "unmatched", "musicbrainz_artist_id": None, "genres": []}
    if len(exact) != 1:
        return {"match_status": "ambiguous", "musicbrainz_artist_id": None, "genres": []}

    mbid = exact[0]["id"]
    details = _limited_request(
        requester,
        API_ROOT + f"/artist/{mbid}?" + urlencode({"inc": "genres", "fmt": "json"}),
        headers,
        sleep,
    )
    raw_genres = details.get("genres", []) if isinstance(details, dict) else []
    genres = sorted(
        {
            item["name"].strip()
            for item in raw_genres
            if isinstance(item, dict) and isinstance(item.get("name"), str) and item["name"].strip()
        },
        key=str.casefold,
    )
    return {
        "match_status": "matched",
        "musicbrainz_artist_id": mbid,
        "genres": genres,
    }

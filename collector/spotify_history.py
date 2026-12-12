"""Allow-listed parsing for Spotify's Extended Streaming History export."""

from __future__ import annotations

from datetime import date, datetime, timezone
import hashlib
import json
from pathlib import Path
from typing import Any, Iterable
from zoneinfo import ZoneInfo
import zipfile


UTC = timezone.utc
ISTANBUL = ZoneInfo("Europe/Istanbul")


def _utc_iso(value: datetime) -> str:
    return value.astimezone(UTC).isoformat()


def _parse_play(record: dict[str, Any]) -> dict[str, Any] | None:
    track_uri = record.get("spotify_track_uri")
    track_name = record.get("master_metadata_track_name")
    artist_name = record.get("master_metadata_album_artist_name")
    timestamp = record.get("ts")
    if not (isinstance(track_uri, str) and track_uri.startswith("spotify:track:")
            and isinstance(track_name, str) and track_name.strip()
            and isinstance(artist_name, str) and artist_name.strip()
            and isinstance(timestamp, str)):
        return None

    try:
        played_at = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("Spotify history contains an invalid timestamp") from exc
    if played_at.tzinfo is None:
        raise ValueError("Spotify history timestamps must include a timezone")
    played_at = played_at.astimezone(UTC)

    raw_duration = record.get("ms_played")
    if isinstance(raw_duration, bool):
        raise ValueError("Spotify listening duration must be a non-negative integer")
    try:
        listened_ms = int(raw_duration)
    except (TypeError, ValueError) as exc:
        raise ValueError("Spotify listening duration must be a non-negative integer") from exc
    if str(raw_duration).strip() != str(listened_ms) or listened_ms < 0:
        raise ValueError("Spotify listening duration must be a non-negative integer")

    normalized_artist = " ".join(artist_name.casefold().split())
    artist_key = "name:" + hashlib.sha256(normalized_artist.encode("utf-8")).hexdigest()
    identity = f"{track_uri}\0{_utc_iso(played_at)}"
    record_id = "spotify-play:" + hashlib.sha256(identity.encode("utf-8")).hexdigest()
    return {
        "source_record_id": record_id,
        "played_at_utc": _utc_iso(played_at),
        # Keep Spotify's explicit stream timestamp and duration separate; do
        # not infer a wall-clock listening interval from the duration.
        "start_utc": None,
        "end_utc": None,
        "source_timezone": "UTC",
        "source_method": "export",
        "track_id": track_uri,
        "track_name": track_name.strip(),
        "artist_key": artist_key,
        "artist_id": None,
        "artist_name": artist_name.strip(),
        "listened_ms": listened_ms,
    }


def _read_audio_records(archive: zipfile.ZipFile) -> Iterable[dict[str, Any]]:
    members = [
        name for name in archive.namelist()
        if Path(name).name.startswith("Streaming_History_Audio") and name.endswith(".json")
    ]
    for member in sorted(members):
        try:
            payload = json.loads(archive.read(member).decode("utf-8-sig"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Spotify audio history file is not valid JSON") from exc
        if not isinstance(payload, list):
            raise ValueError("Spotify audio history must contain a JSON array")
        for row in payload:
            if not isinstance(row, dict):
                raise ValueError("Spotify audio history rows must be JSON objects")
            yield row


def parse_extended_history_zip(path: str | Path, start_date: str | date = "2025-01-01") -> list[dict[str, Any]]:
    """Parse audio tracks from a Spotify ZIP without retaining raw export fields.

    ``start_date`` is an inclusive Europe/Istanbul calendar date. Only the
    timestamp, track/artist metadata, and listened duration are returned.
    """
    first_local_date = date.fromisoformat(start_date) if isinstance(start_date, str) else start_date
    rows: list[dict[str, Any]] = []
    try:
        with zipfile.ZipFile(path) as archive:
            for record in _read_audio_records(archive):
                normalized = _parse_play(record)
                if normalized is None:
                    continue
                played_at = datetime.fromisoformat(normalized["played_at_utc"])
                if played_at.astimezone(ISTANBUL).date() < first_local_date:
                    continue
                rows.append(normalized)
    except (OSError, zipfile.BadZipFile) as exc:
        raise ValueError("Spotify history archive could not be read") from exc
    return rows

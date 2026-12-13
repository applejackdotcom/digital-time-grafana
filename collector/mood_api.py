"""Local mood-logging service behind the panel's 1-5 buttons.

Grafana only has a read-only database role, so the panel cannot write.  This
small stdlib HTTP server accepts one kind of request (a 1-5 mood score) from
the local Grafana origin and inserts it into ``mood_entries``.  It is meant to
listen on 127.0.0.1 only.
"""

from __future__ import annotations

from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from typing import Any, Callable
import uuid


MOOD_LABELS = {5: "Süper", 4: "İyi", 3: "İdare", 2: "Kötü", 1: "Berbat"}
DEFAULT_ORIGINS = ("http://localhost:3000", "http://127.0.0.1:3000")
MAX_BODY_BYTES = 1024

Inserter = Callable[[dict[str, Any]], None]


def allowed_origins(raw: str | None) -> frozenset[str]:
    values = [item.strip().rstrip("/") for item in (raw or "").split(",") if item.strip()]
    return frozenset(values or DEFAULT_ORIGINS)


def mood_entry(payload: Any, now: datetime | None = None) -> dict[str, Any]:
    """Validate a request body and build the row to insert."""
    if not isinstance(payload, dict):
        raise ValueError("Body must be a JSON object")
    score = payload.get("score")
    if isinstance(score, bool) or not isinstance(score, int) or score not in MOOD_LABELS:
        raise ValueError("score must be an integer from 1 to 5")
    dataset_kind = payload.get("dataset_kind", "personal")
    if dataset_kind not in {"personal", "synthetic"}:
        raise ValueError("dataset_kind must be personal or synthetic")
    logged_at = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return {
        "dataset_kind": dataset_kind,
        "entry_id": str(uuid.uuid4()),
        "logged_at_utc": logged_at.isoformat(),
        "score": score,
    }


def insert_mood_entry(entry: dict[str, Any]) -> None:
    from collector.storage import connect

    with connect() as connection:
        connection.execute(
            "INSERT INTO mood_entries (dataset_kind, entry_id, logged_at_utc, score) VALUES (%s, %s, %s, %s)",
            (entry["dataset_kind"], entry["entry_id"], entry["logged_at_utc"], entry["score"]),
        )


def make_handler(origins: frozenset[str], insert: Inserter) -> type[BaseHTTPRequestHandler]:
    class MoodHandler(BaseHTTPRequestHandler):
        server_version = "digital-time-mood"

        def log_message(self, format: str, *args: Any) -> None:  # noqa: A002 - stdlib signature
            return  # no request logs: they would hold personal timestamps

        def _origin(self) -> str | None:
            origin = (self.headers.get("Origin") or "").rstrip("/")
            return origin if origin in origins else None

        def _send(self, status: int, body: dict[str, Any] | None, origin: str | None) -> None:
            data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else b""
            self.send_response(status)
            if origin:
                self.send_header("Access-Control-Allow-Origin", origin)
                self.send_header("Vary", "Origin")
            if body is not None:
                self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            if data:
                self.wfile.write(data)

        def do_OPTIONS(self) -> None:  # noqa: N802 - stdlib naming
            origin = self._origin()
            if self.path != "/mood" or origin is None:
                self._send(403, {"error": "origin not allowed"}, None)
                return
            self.send_response(204)
            self.send_header("Access-Control-Allow-Origin", origin)
            self.send_header("Access-Control-Allow-Methods", "POST")
            self.send_header("Access-Control-Allow-Headers", "Content-Type")
            self.send_header("Access-Control-Max-Age", "600")
            self.send_header("Vary", "Origin")
            self.send_header("Content-Length", "0")
            self.end_headers()

        def do_GET(self) -> None:  # noqa: N802
            if self.path == "/health":
                self._send(200, {"status": "ok"}, self._origin())
            else:
                self._send(404, {"error": "not found"}, self._origin())

        def do_POST(self) -> None:  # noqa: N802
            origin = self._origin()
            if origin is None:
                self._send(403, {"error": "origin not allowed"}, None)
                return
            if self.path != "/mood":
                self._send(404, {"error": "not found"}, origin)
                return
            if not (self.headers.get("Content-Type") or "").startswith("application/json"):
                self._send(415, {"error": "use application/json"}, origin)
                return
            try:
                length = int(self.headers.get("Content-Length") or 0)
            except ValueError:
                length = -1
            if length <= 0 or length > MAX_BODY_BYTES:
                self._send(400, {"error": "invalid body size"}, origin)
                return
            try:
                entry = mood_entry(json.loads(self.rfile.read(length)))
            except (ValueError, json.JSONDecodeError) as exc:
                self._send(400, {"error": str(exc)}, origin)
                return
            try:
                insert(entry)
            except Exception:  # noqa: BLE001 - report without leaking connection details
                self._send(503, {"error": "database unavailable"}, origin)
                return
            self._send(201, {**entry, "label": MOOD_LABELS[entry["score"]]}, origin)

    return MoodHandler


def serve(host: str, port: int, insert: Inserter = insert_mood_entry) -> None:
    origins = allowed_origins(os.environ.get("MOOD_ALLOWED_ORIGINS"))
    server = ThreadingHTTPServer((host, port), make_handler(origins, insert))
    print(json.dumps({"service": "mood", "host": host, "port": port, "origins": sorted(origins)}), flush=True)
    try:
        server.serve_forever()
    finally:
        server.server_close()

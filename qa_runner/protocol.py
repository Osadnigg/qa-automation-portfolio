"""JSONL event protocol v1 between the pytest plugin (single writer) and the GUI (reader)."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path

SCHEMA_VERSION = 1
MAX_FIELD_CHARS = 256 * 1024
MAX_LINE_BYTES = 4 * 1024 * 1024

EVENT_TYPES = {
    "session_started",
    "collection_error",
    "collection_finished",
    "test_started",
    "test_phase",
    "test_finished",
    "stop_acknowledged",
    "internal_error",
    "interrupted",
    "session_finished",
}


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def clip(text: str | None, limit: int = MAX_FIELD_CHARS) -> tuple[str, bool]:
    """Return (text, truncated)."""
    if text is None:
        return "", False
    if len(text) <= limit:
        return text, False
    return text[:limit] + "\n... [truncated]", True


class EventEmitter:
    """Append-only writer. One record per line, flushed after each write."""

    def __init__(self, path: str | os.PathLike, run_id: str):
        self.path = Path(path)
        self.run_id = run_id
        self.seq = 0
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.path, "a", encoding="utf-8", newline="\n")

    def emit(self, type_: str, data: dict) -> None:
        if self._fh is None:
            return
        self.seq += 1
        record = {"v": SCHEMA_VERSION, "run_id": self.run_id, "seq": self.seq, "ts": utc_now_iso(), "type": type_, "data": data}
        self._fh.write(json.dumps(record, ensure_ascii=False, default=str) + "\n")
        self._fh.flush()

    def close(self) -> None:
        if self._fh is not None:
            self._fh.close()
            self._fh = None


class JsonlReader:
    """Incremental reader: keeps a byte offset and an incomplete-line buffer, validates envelopes."""

    def __init__(self, path: str | os.PathLike, run_id: str | None = None):
        self.path = Path(path)
        self.run_id = run_id
        self.offset = 0
        self._buf = b""
        self.last_seq = 0
        self.warnings: list[str] = []

    def poll(self, max_bytes: int = 256 * 1024) -> list[dict]:
        if not self.path.exists():
            return []
        with open(self.path, "rb") as fh:
            fh.seek(self.offset)
            chunk = fh.read(max_bytes)
        if not chunk:
            return []
        self.offset += len(chunk)
        self._buf += chunk
        *lines, self._buf = self._buf.split(b"\n")
        if len(self._buf) > MAX_LINE_BYTES:
            self.warnings.append("event line exceeds size limit, dropped")
            self._buf = b""
        events = []
        for raw in lines:
            event = self._parse(raw)
            if event is not None:
                events.append(event)
        return events

    def finish(self) -> list[dict]:
        """Drain to EOF. An unterminated last line is a protocol warning, never a crash."""
        events: list[dict] = []
        while True:
            batch = self.poll()
            if not batch and (not self.path.exists() or self.offset >= self.path.stat().st_size):
                break
            events.extend(batch)
        if self._buf.strip():
            self.warnings.append("incomplete last event line ignored")
            self._buf = b""
        return events

    def _parse(self, raw: bytes) -> dict | None:
        if not raw.strip():
            return None
        try:
            event = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            self.warnings.append(f"malformed event: {exc}")
            return None
        problem = validate_event(event, self.run_id)
        if problem:
            self.warnings.append(problem)
            return None
        seq = event["seq"]
        if seq <= self.last_seq:
            self.warnings.append(f"duplicate or out-of-order seq {seq}")
            return None
        if seq != self.last_seq + 1:
            self.warnings.append(f"missing events between seq {self.last_seq} and {seq}")
        self.last_seq = seq
        return event


def validate_event(event: object, run_id: str | None = None) -> str | None:
    if not isinstance(event, dict):
        return "event is not an object"
    if event.get("v") != SCHEMA_VERSION:
        return f"unsupported schema version {event.get('v')!r}"
    if run_id is not None and event.get("run_id") != run_id:
        return "event from another run ignored"
    if not isinstance(event.get("seq"), int) or event["seq"] < 1:
        return "invalid seq"
    if event.get("type") not in EVENT_TYPES:
        return f"unknown event type {event.get('type')!r}"
    if not isinstance(event.get("data"), dict):
        return "event data is not an object"
    return None

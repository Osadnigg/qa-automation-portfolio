import json

from qa_runner.protocol import EventEmitter, JsonlReader


def test_roundtrip(tmp_path):
    path = tmp_path / "events.jsonl"
    em = EventEmitter(path, "r1")
    em.emit("session_started", {"pid": 1})
    em.emit("test_started", {"nodeid": "a::b"})
    em.close()
    events = JsonlReader(path, "r1").finish()
    assert [e["seq"] for e in events] == [1, 2]
    assert events[1]["data"]["nodeid"] == "a::b"


def test_partial_line_waits_for_newline(tmp_path):
    path = tmp_path / "events.jsonl"
    line = json.dumps({"v": 1, "run_id": "r1", "seq": 1, "ts": "x", "type": "test_started", "data": {"nodeid": "n"}})
    path.write_bytes(line[:20].encode())
    reader = JsonlReader(path, "r1")
    assert reader.poll() == []
    with open(path, "ab") as fh:
        fh.write(line[20:].encode() + b"\n")
    assert len(reader.poll()) == 1


def test_bad_records_are_warnings_not_crashes(tmp_path):
    path = tmp_path / "events.jsonl"
    good = {"v": 1, "run_id": "r1", "ts": "x", "type": "test_started", "data": {"nodeid": "n"}}
    lines = [
        "not json",
        json.dumps({**good, "seq": 1}),
        json.dumps({**good, "seq": 1}),  # duplicate
        json.dumps({**good, "seq": 2, "run_id": "other"}),  # foreign run
        json.dumps({**good, "seq": 3, "type": "bogus"}),
        json.dumps({**good, "seq": 5}),  # gap
    ]
    path.write_text("\n".join(lines) + "\n{\"unterminated", encoding="utf-8")
    reader = JsonlReader(path, "r1")
    events = reader.finish()
    assert [e["seq"] for e in events] == [1, 5]
    joined = " | ".join(reader.warnings)
    for fragment in ("malformed", "duplicate", "another run", "unknown event type", "missing events", "incomplete last"):
        assert fragment in joined

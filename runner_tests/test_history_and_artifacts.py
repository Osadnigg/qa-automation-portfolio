import pytest

from qa_runner import history
from qa_runner.artifacts import find_artifacts, resolve_run_relative
from qa_runner.commands import RunRequest, build_run_command, validate_request
from qa_runner.run_state import RunState


def test_run_ids_are_unique_and_sortable():
    ids = {history.new_run_id() for _ in range(50)}
    assert len(ids) == 50
    assert all(i[8] == "T" and i.endswith(i[-8:]) for i in ids)


def test_list_runs_newest_first_and_skips_corrupt(tmp_path):
    for rid in ("20261101T100000Z-aaaa0000", "20261102T100000Z-bbbb0000"):
        d = history.create_run_dir(rid, tmp_path)
        history.write_json_atomic(d / "run.json", {"id": rid})
    (tmp_path / "20261103T100000Z-broken00").mkdir()
    (tmp_path / "20261103T100000Z-broken00" / "run.json").write_text("{nope")

    runs = history.list_runs(tmp_path)

    assert [r["id"] for r in runs] == ["20261102T100000Z-bbbb0000", "20261101T100000Z-aaaa0000"]
    assert runs[0]["summary"] is None


def test_delete_refuses_paths_outside_root(tmp_path):
    with pytest.raises(ValueError):
        history.delete_run("../outside", tmp_path)


def test_artifacts_stay_inside_run_dir(tmp_path):
    run = tmp_path / "run"
    folder = run / "artifacts" / "tests-ui-test-x"
    folder.mkdir(parents=True)
    (folder / "test-failed-1.png").write_bytes(b"png")
    (folder / "trace.zip").write_bytes(b"zip")
    (folder / "notes.txt").write_text("ignored")

    found = find_artifacts(run, str(folder))

    assert {a["kind"] for a in found} == {"screenshot", "trace"}
    assert resolve_run_relative(run, found[0]["path"]) is not None
    assert resolve_run_relative(run, "../../etc/passwd") is None
    assert find_artifacts(run, str(tmp_path)) == []  # folder outside run dir


def test_state_roundtrip():
    s = RunState("r1")
    s.apply({"type": "collection_finished", "data": {"total": 1, "items": [{"nodeid": "a::b", "path": "a", "name": "b", "line": 3, "markers": ["ui"]}]}})
    s.apply({"type": "test_finished", "data": {"nodeid": "a::b", "status": "failed", "duration_s": 1.5, "artifacts": []}})

    restored = RunState.from_dict(s.to_dict())

    assert restored.results["a::b"].status == "failed"
    assert restored.cases["a::b"].kind == "UI"
    assert restored.failed_nodeids() == ["a::b"]


def test_run_command_uses_markers_or_nodeids(tmp_path):
    preset = build_run_command(RunRequest("smoke"), "r", tmp_path).args
    custom = build_run_command(RunRequest("custom", ("tests/a.py::t",), headed=True), "r", tmp_path).args

    assert ["-m", "smoke"] == preset[preset.index("-m", 3):preset.index("-m", 3) + 2]
    assert "tests/a.py::t" in custom and "--headed" in custom and "smoke" not in custom
    assert "addopts=" in preset  # CLI html/allure output is not inherited
    assert validate_request(RunRequest("custom")) == "No tests selected"

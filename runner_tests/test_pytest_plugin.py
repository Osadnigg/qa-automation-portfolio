import subprocess
import sys

from qa_runner import aggregation as agg


def test_statuses_and_counts(sample_project, run_plugin):
    exit_code, state, reader = run_plugin(sample_project)

    assert exit_code == 1
    assert reader.warnings == []
    assert state.collected == 7
    statuses = {nid.split("::")[1]: r.status for nid, r in state.results.items()}
    assert statuses == {
        "test_pass": agg.PASSED,
        "test_fail": agg.FAILED,
        "test_skip": agg.SKIPPED,
        "test_xfail": agg.XFAILED,
        "test_setup_error": agg.ERROR,
        "test_param[1]": agg.PASSED,
        "test_param[2]": agg.PASSED,
    }
    assert state.session_finished["exit_code"] == 1
    assert state.session_finished["completed"] == 7


def test_failure_details_are_captured(sample_project, run_plugin):
    _, state, _ = run_plugin(sample_project)

    fail = state.results["test_sample.py::test_fail"]
    assert "boom" in fail.error_text
    param = state.results["test_sample.py::test_param[1]"]
    assert any("value 1" in s["text"] for p in param.phases for s in p["sections"])


def test_collection_metadata(sample_project, run_plugin):
    _, state, _ = run_plugin(sample_project, "--collect-only")

    case = state.cases["test_sample.py::test_xfail"]
    assert case.path == "test_sample.py"
    assert case.line == 14  # 1-based; pytest points at the first decorator line
    assert "xfail" in case.markers
    assert all(r.status == agg.QUEUED for r in state.results.values())


def test_stop_file_cancels_before_first_test(sample_project, run_plugin):
    exit_code, state, _ = run_plugin(sample_project, stop=True)

    assert exit_code == 2
    assert state.stop_acknowledged
    assert state.completed == 0


def test_plugin_is_noop_without_options(sample_project):
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "qa_runner.pytest_plugin", "-q", "-o", "addopts=", "-p", "no:cacheprovider", "-k", "test_pass"],
        cwd=sample_project, capture_output=True, text=True,
        env={**__import__("os").environ, "PYTHONPATH": str(__import__("qa_runner.commands").commands.REPO_ROOT)},
    )
    assert proc.returncode == 0
    assert not list(sample_project.glob("*.jsonl"))

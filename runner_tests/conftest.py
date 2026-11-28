import os
import subprocess
import sys
import textwrap
from pathlib import Path

import pytest

from qa_runner.commands import REPO_ROOT
from qa_runner.protocol import JsonlReader
from qa_runner.run_state import RunState

SAMPLE_TESTS = '''
import pytest

def test_pass():
    assert True

def test_fail():
    assert 1 == 2, "boom"

@pytest.mark.skip(reason="not today")
def test_skip():
    pass

@pytest.mark.xfail(reason="known bug")
def test_xfail():
    assert False

@pytest.fixture
def broken():
    raise RuntimeError("setup exploded")

def test_setup_error(broken):
    pass

@pytest.mark.parametrize("n", [1, 2])
def test_param(n):
    print(f"value {n}")
    assert n > 0
'''


@pytest.fixture
def sample_project(tmp_path) -> Path:
    project = tmp_path / "project"
    project.mkdir()
    (project / "test_sample.py").write_text(textwrap.dedent(SAMPLE_TESTS), encoding="utf-8")
    return project


@pytest.fixture
def run_plugin(tmp_path):
    """Run pytest with the plugin in a subprocess; return (exit_code, RunState, reader)."""

    def _run(project: Path, *extra: str, run_id: str = "t1", stop: bool = False):
        run_dir = tmp_path / f"run-{run_id}"
        run_dir.mkdir()
        events = run_dir / "events.jsonl"
        stop_file = run_dir / "stop.request"
        if stop:
            stop_file.write_text("stop")
        env = dict(os.environ, PYTHONPATH=str(REPO_ROOT))
        env.pop("PYTEST_ADDOPTS", None)
        args = [
            sys.executable, "-m", "pytest", "-p", "qa_runner.pytest_plugin", "-p", "no:cacheprovider",
            "-o", "addopts=", f"--qa-run-id={run_id}", f"--qa-events={events}", f"--qa-stop-file={stop_file}",
            "-q", *extra,
        ]
        proc = subprocess.run(args, cwd=project, env=env, capture_output=True, text=True, timeout=120)
        reader = JsonlReader(events, run_id)
        state = RunState(run_id)
        for e in reader.finish():
            state.apply(e)
        return proc.returncode, state, reader

    return _run


@pytest.fixture(scope="session")
def qapp():
    """One QApplication (offscreen) for every Qt test in the session."""
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])

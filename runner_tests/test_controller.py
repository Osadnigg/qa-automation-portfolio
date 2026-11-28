"""Controller end-to-end on a temporary project, headless Qt (no window, no network)."""

import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEventLoop, QTimer  # noqa: E402

from qa_runner import aggregation as agg  # noqa: E402
from qa_runner import commands, history  # noqa: E402
from qa_runner.commands import RunRequest  # noqa: E402

SLOW_TEST = '''
import time

def test_a():
    time.sleep(0.6)

def test_b():
    time.sleep(0.6)

def test_c():
    time.sleep(0.6)
'''


@pytest.fixture(scope="module")
def qapp():
    return QCoreApplication.instance() or QCoreApplication([])


@pytest.fixture
def controller(qapp, sample_project, tmp_path, monkeypatch):
    from qa_runner.controller import RunController

    monkeypatch.setattr(commands, "REPO_ROOT", sample_project)
    monkeypatch.setattr(commands, "TEST_ROOT", ".")
    monkeypatch.setattr(history, "RUNS_DIR", tmp_path / "runs")
    return RunController()


def wait_for(signal, timeout_ms=60000):
    loop = QEventLoop()
    got = []
    signal.connect(lambda *a: (got.append(a), loop.quit()))
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    assert got, "timed out waiting for signal"
    return got[0]


def test_discovery(controller):
    controller.discover()
    ok, message = wait_for(controller.discovery_finished)

    assert ok, message
    assert controller.discovered.collected == 7


def test_run_produces_summary_and_history(controller, tmp_path):
    assert controller.start(RunRequest("all")) is None
    (summary,) = wait_for(controller.run_finished)

    assert summary["terminal_state"] == agg.RUN_FAILED
    assert summary["counts"]["passed"] == 3 and summary["counts"]["error"] == 1
    assert summary["report"] == "report.html"
    runs = history.list_runs()
    assert runs[0]["state"] == agg.RUN_FAILED and runs[0]["summary"]["completed"] == 7
    assert (tmp_path / "runs" / summary["run_id"] / "console.log").read_text(encoding="utf-8")


def test_rerun_failed_only(controller):
    controller.start(RunRequest("all"))
    (first,) = wait_for(controller.run_finished)
    failed = tuple(controller.state.failed_nodeids())

    controller.start(RunRequest("rerun", failed, parent_run_id=first["run_id"]))
    (second,) = wait_for(controller.run_finished)

    assert second["collected"] == 2
    assert set(controller.state.results) == set(failed)


def test_soft_stop_after_current_test(controller, sample_project):
    (sample_project / "test_sample.py").write_text(SLOW_TEST, encoding="utf-8")
    controller.start(RunRequest("all"))
    wait_for(controller.test_changed)  # first test started
    controller.request_stop()
    (summary,) = wait_for(controller.run_finished)

    assert summary["terminal_state"] == agg.RUN_CANCELLED
    assert 1 <= summary["completed"] < 3

"""GUI smoke test: real widgets offscreen on a temporary project (no network, no browser)."""

import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from qa_runner import aggregation as agg  # noqa: E402
from qa_runner import commands, history  # noqa: E402


@pytest.fixture
def window(qapp, sample_project, tmp_path, monkeypatch):
    from qa_runner.controller import RunController
    from qa_runner.ui.main_window import MainWindow

    monkeypatch.setattr(commands, "REPO_ROOT", sample_project)
    monkeypatch.setattr(commands, "TEST_ROOT", ".")
    monkeypatch.setattr(history, "RUNS_DIR", tmp_path / "runs")
    w = MainWindow(RunController())
    w.show()
    yield w
    w.c.state_changed.disconnect()
    w.hide()
    w.deleteLater()


def wait_for(signal, timeout_ms=60000):
    loop = QEventLoop()
    got = []
    signal.connect(lambda *a: (got.append(a), loop.quit()))
    QTimer.singleShot(timeout_ms, loop.quit)
    loop.exec()
    assert got, "timed out"
    return got[0]


def test_discovery_fills_explorer_and_presets(window):
    window.c.discover()
    wait_for(window.c.discovery_finished)
    ex = window.runner.explorer

    assert len(ex.leaves) == 7
    assert ex.preset == "all" and len(ex.selected_nodeids()) == 7
    assert window.runner.btn_run.isEnabled()

    ex.select_nodeids(["test_sample.py::test_pass"])
    assert ex.preset == "custom" and ex.selected_nodeids() == ["test_sample.py::test_pass"]


def test_run_updates_cards_results_and_history(window):
    window.c.discover()
    wait_for(window.c.discovery_finished)
    window.runner.run()
    wait_for(window.c.run_finished)
    QApplication.processEvents()
    r = window.runner

    assert r.card_pass.value.text() == "3"
    assert r.card_fail.value.text() == "2"  # 1 failed + 1 setup error
    assert r.card_skip.value.text() == "2"  # 1 skipped + 1 xfail
    assert r.results.model.rowCount() == 7
    assert r.btn_rerun.isVisibleTo(window) and "(2)" in r.btn_rerun.text()
    assert window.runner.explorer.preset == "all"  # result icons must not reset the preset

    window._show(1)
    assert window.history.model.rowCount() == 1
    assert window.history.model.runs[0]["state"] == agg.RUN_FAILED

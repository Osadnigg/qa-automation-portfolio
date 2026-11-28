"""pytest plugin that streams structured events for the GUI.

Activated only with `-p qa_runner.pytest_plugin --qa-events=...`. Without --qa-events it is a no-op,
so a normal `pytest` run is unchanged. No Qt imports here.
"""

from __future__ import annotations

import os
import time
from pathlib import Path

import pytest

from qa_runner.aggregation import reduce_phases
from qa_runner.artifacts import find_artifacts
from qa_runner.protocol import EventEmitter, clip

PLUGIN_NAME = "qa_runner_live"


def pytest_addoption(parser):
    group = parser.getgroup("qa-runner", "QA Test Runner (GUI) live events")
    group.addoption("--qa-run-id", default=None, help="run id used in every event")
    group.addoption("--qa-events", default=None, help="path of the events.jsonl file to append to")
    group.addoption("--qa-stop-file", default=None, help="if this file appears, stop after the current test")


def pytest_configure(config):
    events = config.getoption("--qa-events")
    run_id = config.getoption("--qa-run-id")
    if not events:
        return
    if not run_id:
        raise pytest.UsageError("--qa-events requires --qa-run-id")
    config.pluginmanager.register(RunnerPlugin(config, events, run_id), PLUGIN_NAME)


class RunnerPlugin:
    def __init__(self, config, events_path: str, run_id: str):
        self.config = config
        self.emitter = EventEmitter(events_path, run_id)
        self.run_dir = Path(events_path).resolve().parent
        stop = config.getoption("--qa-stop-file")
        self.stop_file = Path(stop) if stop else None
        self.collect_only = bool(config.option.collectonly)
        self.session = None
        self.t0 = time.perf_counter()
        self.deselected = 0
        self.collection_errors = 0
        self.total = 0
        self.completed = 0
        self.stop_acknowledged = False
        self.phases: dict[str, dict] = {}
        self.test_t0: dict[str, float] = {}
        self.statuses: dict[str, str] = {}
        self.output_paths: dict[str, str] = {}

    # ---------- session ----------

    def pytest_sessionstart(self, session):
        self.session = session
        self.t0 = time.perf_counter()
        self.emitter.emit(
            "session_started",
            {"mode": "collect" if self.collect_only else "run", "pytest_version": pytest.__version__, "pid": os.getpid()},
        )

    def pytest_collectreport(self, report):
        if report.failed:
            self.collection_errors += 1
            text, truncated = clip(str(report.longrepr))
            self.emitter.emit("collection_error", {"nodeid": report.nodeid, "longrepr": text, "truncated": truncated})

    def pytest_deselected(self, items):
        self.deselected += len(items)

    def pytest_collection_finish(self, session):
        self.total = len(session.items)
        items = []
        for item in session.items:
            path = Path(str(item.path)).resolve()
            try:
                rel = path.relative_to(Path(str(self.config.rootpath)).resolve()).as_posix()
            except ValueError:
                rel = path.as_posix()
            line = item.location[1]
            items.append(
                {
                    "nodeid": item.nodeid,
                    "path": rel,
                    "name": item.name,
                    "line": line + 1 if isinstance(line, int) else None,
                    "markers": sorted({m.name for m in item.iter_markers()}),
                }
            )
        self.emitter.emit(
            "collection_finished",
            {"total": self.total, "deselected": self.deselected, "collection_errors": self.collection_errors, "items": items},
        )

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        if self.collect_only or self.collection_errors:
            return None
        if self._stop_requested():
            self._ack_stop("before first test")
            pytest.exit("QA Runner: stop requested", returncode=2)
        return None

    # ---------- per test ----------

    def pytest_runtest_logstart(self, nodeid, location):
        self.test_t0[nodeid] = time.perf_counter()
        self.emitter.emit("test_started", {"nodeid": nodeid})

    @pytest.hookimpl(hookwrapper=True)
    def pytest_fixture_setup(self, fixturedef, request):
        outcome = yield
        if fixturedef.argname == "output_path" and outcome.excinfo is None:
            self.output_paths[request.node.nodeid] = outcome.get_result()

    def pytest_runtest_logreport(self, report):
        if report.when not in ("setup", "call", "teardown"):
            return
        wasxfail = getattr(report, "wasxfail", None)
        self.phases.setdefault(report.nodeid, {})[report.when] = {"outcome": report.outcome, "wasxfail": wasxfail}
        longrepr, truncated = clip(report.longreprtext if (report.failed or report.skipped) else "")
        sections = []
        for name, text in report.sections:
            body, cut = clip(text)
            truncated = truncated or cut
            sections.append({"name": name, "text": body})
        self.emitter.emit(
            "test_phase",
            {
                "nodeid": report.nodeid,
                "phase": report.when,
                "outcome": report.outcome,
                "duration_s": round(report.duration, 4),
                "wasxfail": wasxfail,
                "longrepr": longrepr,
                "sections": sections,
                "truncated": truncated,
            },
        )

    def pytest_runtest_logfinish(self, nodeid, location):
        status = reduce_phases(self.phases.get(nodeid, {}))
        self.statuses[nodeid] = status
        self.completed += 1
        started = self.test_t0.pop(nodeid, None)
        duration = time.perf_counter() - started if started is not None else 0.0
        phases = self.phases.get(nodeid, {})
        artifacts = find_artifacts(self.run_dir, self.output_paths.get(nodeid))
        self.emitter.emit(
            "test_finished",
            {
                "nodeid": nodeid,
                "status": status,
                "duration_s": round(duration, 4),
                "failed_phases": [p for p, r in phases.items() if r["outcome"] == "failed"],
                "artifacts": artifacts,
            },
        )
        if self.session is not None and self.completed < self.total and self._stop_requested():
            self._ack_stop("after current test")
            self.session.shouldstop = "QA Runner: stop requested"

    # ---------- errors and finish ----------

    def pytest_internalerror(self, excrepr, excinfo):
        text, truncated = clip(str(excrepr))
        self.emitter.emit("internal_error", {"message": text, "truncated": truncated})

    def pytest_keyboard_interrupt(self, excinfo):
        self.emitter.emit("interrupted", {"message": str(excinfo.value)[:2000]})

    @pytest.hookimpl(hookwrapper=True, tryfirst=True)
    def pytest_sessionfinish(self, session, exitstatus):
        yield
        counts: dict[str, int] = {}
        for s in self.statuses.values():
            counts[s] = counts.get(s, 0) + 1
        self.emitter.emit(
            "session_finished",
            {
                "exit_code": int(exitstatus),
                "duration_s": round(time.perf_counter() - self.t0, 4),
                "counts": counts,
                "total": self.total,
                "completed": self.completed,
                "collection_errors": self.collection_errors,
                "stop_acknowledged": self.stop_acknowledged,
            },
        )

    def pytest_unconfigure(self, config):
        self.emitter.close()

    # ---------- helpers ----------

    def _stop_requested(self) -> bool:
        return self.stop_file is not None and self.stop_file.exists()

    def _ack_stop(self, when: str) -> None:
        if not self.stop_acknowledged:
            self.stop_acknowledged = True
            self.emitter.emit("stop_acknowledged", {"reason": "user_requested", "when": when})

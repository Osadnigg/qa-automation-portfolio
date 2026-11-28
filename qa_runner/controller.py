"""RunController: the only place that starts, stops and finalizes pytest processes.
Widgets send intents and subscribe to signals; they never launch pytest themselves."""

from __future__ import annotations

import codecs
import shutil
import sys
import tempfile
import threading
from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QObject, QProcess, QProcessEnvironment, QTimer, Signal

from qa_runner import __version__, history
from qa_runner import aggregation as agg
from qa_runner.commands import Command, RunRequest, build_discovery_command, build_run_command
from qa_runner.process_tree import capture_identity, terminate_owned_tree
from qa_runner.protocol import JsonlReader
from qa_runner.run_state import RunState

# Controller states
DISCOVERING, DISCOVERY_ERROR, IDLE = "DISCOVERING", "DISCOVERY_ERROR", "IDLE"
STARTING, RUNNING, STOPPING, FINALIZING = "STARTING", "RUNNING", "STOPPING", "FINALIZING"
ACTIVE_STATES = {STARTING, RUNNING, STOPPING, FINALIZING}


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


class _StreamDecoder:
    """Incremental UTF-8 decoding into complete lines for one pipe."""

    def __init__(self):
        self._dec = codecs.getincrementaldecoder("utf-8")(errors="replace")
        self._buf = ""

    def feed(self, data: bytes, final: bool = False) -> list[str]:
        self._buf += self._dec.decode(data, final=final)
        *lines, self._buf = self._buf.split("\n")
        if final and self._buf:
            lines.append(self._buf)
            self._buf = ""
        return [ln.rstrip("\r") for ln in lines]


class RunController(QObject):
    state_changed = Signal(str, str)  # controller state, message
    discovery_finished = Signal(bool, str)  # ok, message
    collection_changed = Signal()  # active run collection replaced
    test_changed = Signal(str)  # nodeid
    log_batch = Signal(list)  # [(hh:mm:ss, source, text)]
    run_finished = Signal(dict)  # summary

    def __init__(self, parent=None):
        super().__init__(parent)
        self.ctl_state = IDLE
        self.discovered: RunState | None = None
        self.state: RunState | None = None
        self.request: RunRequest | None = None
        self.run_dir: Path | None = None
        self.last_summary: dict | None = None
        self._proc: QProcess | None = None
        self._disc_proc: QProcess | None = None
        self._disc_dir: Path | None = None
        self._reader: JsonlReader | None = None
        self._console = None
        self._decoders: dict[str, _StreamDecoder] = {}
        self._identity = None
        self._force_stopped = False
        self._failed_to_start = False
        self._finalized = False
        self._elapsed = QElapsedTimer()
        self._elapsed_final: float | None = None
        self._timer = QTimer(self)
        self._timer.setInterval(120)
        self._timer.timeout.connect(self._poll)

    # ---------- public API ----------

    @property
    def busy(self) -> bool:
        return self.ctl_state in ACTIVE_STATES or self.ctl_state == DISCOVERING

    def elapsed_s(self) -> float:
        if self._elapsed_final is not None:
            return self._elapsed_final
        return self._elapsed.elapsed() / 1000 if self._elapsed.isValid() else 0.0

    def discover(self) -> None:
        if self.busy:
            return
        self._set_state(DISCOVERING, "Discovering tests…")
        self._disc_dir = Path(tempfile.mkdtemp(prefix="qa-runner-discovery-"))
        run_id = "discovery-" + history.new_run_id()
        cmd = build_discovery_command(run_id, self._disc_dir / "events.jsonl")
        proc = QProcess(self)
        self._disc_proc = proc
        self._configure(proc, cmd)
        proc.finished.connect(lambda code, status: self._discovery_done(run_id, code, status))
        proc.errorOccurred.connect(lambda err: err == QProcess.FailedToStart and self._discovery_done(run_id, None, None))
        proc.start()

    def start(self, request: RunRequest) -> str | None:
        """Returns an error message or None."""
        if self.busy:
            return "A run is already active"
        run_id = history.new_run_id()
        run_dir = history.create_run_dir(run_id)
        try:
            cmd = build_run_command(request, run_id, run_dir)
        except ValueError as exc:
            shutil.rmtree(run_dir, ignore_errors=True)
            return str(exc)
        self.request, self.run_dir = request, run_dir
        self.state = RunState(run_id)
        self.last_summary = None
        self._reader = JsonlReader(run_dir / "events.jsonl", run_id)
        self._console = open(run_dir / "console.log", "a", encoding="utf-8")
        self._decoders = {"stdout": _StreamDecoder(), "stderr": _StreamDecoder()}
        self._identity, self._force_stopped, self._failed_to_start, self._finalized = None, False, False, False
        self._elapsed_final = None
        history.write_json_atomic(
            run_dir / "run.json",
            {
                "id": run_id,
                "created_at": _now(),
                "preset": request.preset,
                "title": request.title,
                "nodeids": list(request.nodeids),
                "headed": request.headed,
                "parent_run_id": request.parent_run_id,
                "command": cmd.display(),
                "versions": {"python": sys.version.split()[0], "qa_runner": __version__},
                "state": "running",
            },
        )
        proc = QProcess(self)
        self._proc = proc
        self._configure(proc, cmd)
        proc.readyReadStandardOutput.connect(lambda: self._read_stream("stdout"))
        proc.readyReadStandardError.connect(lambda: self._read_stream("stderr"))
        proc.started.connect(self._on_started)
        proc.finished.connect(self._on_finished)
        proc.errorOccurred.connect(self._on_error)
        self.collection_changed.emit()
        self._log("runner", f"Run {run_id} · {request.title} · {'headed' if request.headed else 'headless'}")
        self._set_state(STARTING, "Collecting selected tests…")
        self._elapsed.start()
        self._timer.start()
        proc.start()
        return None

    def request_stop(self) -> None:
        if self.ctl_state not in (STARTING, RUNNING) or self.run_dir is None:
            return
        (self.run_dir / "stop.request").write_text("stop", encoding="utf-8")
        self._log("runner", "Stop requested: finishing the current test…")
        self._set_state(STOPPING, "Stopping after current test…")

    def force_stop(self) -> None:
        if self._proc is None or self.ctl_state not in (STARTING, RUNNING, STOPPING):
            return
        self._force_stopped = True
        self._log("runner", "Force stop: terminating pytest and its browser processes…")
        identity = self._identity or capture_identity(self._proc.processId())
        if identity is None:
            self._proc.kill()
            return
        threading.Thread(target=terminate_owned_tree, args=(identity,), daemon=True).start()

    # ---------- discovery ----------

    def _discovery_done(self, run_id: str, code, status) -> None:
        if self._disc_proc is None:
            return
        proc, self._disc_proc = self._disc_proc, None
        stderr = bytes(proc.readAllStandardError()).decode("utf-8", "replace")
        stdout = bytes(proc.readAllStandardOutput()).decode("utf-8", "replace")
        state = RunState(run_id)
        for e in JsonlReader(self._disc_dir / "events.jsonl", run_id).finish():
            state.apply(e)
        shutil.rmtree(self._disc_dir, ignore_errors=True)
        if state.collection_errors or code not in (0, 5) or not state.cases and code != 5:
            detail = "\n".join(e.get("longrepr", "") for e in state.collection_errors) or stderr or stdout
            self._set_state(DISCOVERY_ERROR, "Test discovery failed")
            self.discovery_finished.emit(False, detail.strip()[-4000:] or f"pytest exit code {code}")
            return
        self.discovered = state
        self._set_state(IDLE, f"{state.collected} tests discovered")
        self.discovery_finished.emit(True, f"{state.collected} tests discovered")

    # ---------- run process ----------

    def _configure(self, proc: QProcess, cmd: Command) -> None:
        env = QProcessEnvironment()
        for k, v in cmd.env.items():
            env.insert(k, v)
        proc.setProcessEnvironment(env)
        proc.setWorkingDirectory(cmd.cwd)
        proc.setProgram(cmd.program)
        proc.setArguments(cmd.args)

    def _on_started(self) -> None:
        self._identity = capture_identity(self._proc.processId())

    def _on_error(self, error) -> None:
        if error == QProcess.FailedToStart:
            self._failed_to_start = True
            self._log("runner", f"Could not start pytest: {self._proc.errorString()}")
            self._finalize(None, crashed=True)

    def _on_finished(self, exit_code: int, exit_status) -> None:
        crashed = exit_status == QProcess.CrashExit and not self._force_stopped
        self._finalize(exit_code if exit_status == QProcess.NormalExit else None, crashed=crashed)

    def _read_stream(self, source: str) -> None:
        if self._proc is None:
            return
        data = bytes(self._proc.readAllStandardOutput() if source == "stdout" else self._proc.readAllStandardError())
        lines = self._decoders[source].feed(data)
        if lines:
            self._log_many(source, lines)

    def _poll(self) -> None:
        if self._reader is None or self.state is None:
            return
        for event in self._reader.poll():
            self._apply(event)

    def _apply(self, event: dict) -> None:
        t = self.state.apply(event)
        d = event["data"]
        if t == "collection_finished":
            self.collection_changed.emit()
            self._log("runner", f"Collected {self.state.collected} tests")
            if self.ctl_state == STARTING:
                self._set_state(RUNNING, "Running…")
        elif t == "test_started":
            self.test_changed.emit(d["nodeid"])
        elif t == "test_finished":
            self.test_changed.emit(d["nodeid"])
            extra = " · screenshot / trace saved" if d.get("artifacts") else ""
            self._log("runner", f"{d['status'].upper():<8} {d['nodeid']}  ({d.get('duration_s', 0):.2f}s){extra}")
        elif t == "collection_error":
            self._log("runner", f"Collection error in {d.get('nodeid') or 'session'}")
        elif t == "stop_acknowledged":
            self._log("runner", "pytest acknowledged the stop request")

    def _finalize(self, exit_code: int | None, crashed: bool) -> None:
        if self._finalized or self.state is None:
            return
        self._finalized = True
        self._set_state(FINALIZING, "Saving results…")
        self._timer.stop()
        self._elapsed_final = self.elapsed_s()
        if self._proc is not None and not self._failed_to_start:
            for source in ("stdout", "stderr"):
                data = bytes(self._proc.readAllStandardOutput() if source == "stdout" else self._proc.readAllStandardError())
                lines = self._decoders[source].feed(data, final=True)
                if lines:
                    self._log_many(source, lines)
        for event in self._reader.finish():
            self._apply(event)
        self.state.warnings.extend(self._reader.warnings)
        self.state.mark_unfinished()
        counts = self.state.counts()
        terminal, reason = agg.classify_run(
            exit_code,
            crashed=crashed,
            session_finished=self.state.session_finished is not None,
            stop_acknowledged=self.state.stop_acknowledged,
            collection_errors=len(self.state.collection_errors),
            counts=counts,
            force_stopped=self._force_stopped,
        )
        report = self.run_dir / "report.html"
        summary = {
            "run_id": self.state.run_id,
            "finished_at": _now(),
            "elapsed_s": round(self._elapsed_final, 3),
            "exit_code": exit_code,
            "terminal_state": terminal,
            "reason": reason,
            "collected": self.state.collected,
            "completed": self.state.completed,
            "counts": counts,
            "report": "report.html" if report.exists() else None,
            "partial": terminal in (agg.RUN_CANCELLED, agg.RUN_INFRA_ERROR),
            "warnings": self.state.warnings,
            "state": self.state.to_dict(),
        }
        history.write_json_atomic(self.run_dir / "summary.json", summary)
        manifest = history.read_json(self.run_dir / "run.json") or {}
        manifest["state"] = terminal
        history.write_json_atomic(self.run_dir / "run.json", manifest)
        self._log("runner", f"Run finished: {terminal} · {reason} · {self._elapsed_final:.1f}s")
        if self._console:
            self._console.close()
            self._console = None
        for nid in self.state.results:
            self.test_changed.emit(nid)
        self.last_summary = summary
        self._proc = None
        self._set_state(terminal, reason)
        self.run_finished.emit(summary)

    # ---------- helpers ----------

    def _log(self, source: str, text: str) -> None:
        self._log_many(source, [text])

    def _log_many(self, source: str, lines: list[str]) -> None:
        stamp = datetime.now().strftime("%H:%M:%S")
        if self._console:
            self._console.write("".join(f"{stamp} [{source}] {ln}\n" for ln in lines))
            self._console.flush()
        self.log_batch.emit([(stamp, source, ln) for ln in lines])

    def _set_state(self, state: str, message: str) -> None:
        self.ctl_state = state
        self.state_changed.emit(state, message)

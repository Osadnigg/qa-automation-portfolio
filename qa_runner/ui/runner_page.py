"""Runner page: explorer on the left; toolbar, metric cards, progress, results/log on the right."""

from __future__ import annotations

from PySide6.QtCore import QPropertyAnimation, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QSplitter,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qa_runner import aggregation as agg
from qa_runner import controller as ctl
from qa_runner.commands import RunRequest
from qa_runner.ui.components import MetricCard, StatusIcon, fmt_clock, icon_button, open_path
from qa_runner.ui.explorer import TestExplorer
from qa_runner.ui.log_view import LogView
from qa_runner.ui.results import ResultsPanel
from qa_runner.ui.theme import RUN_STYLE, T


class RunnerPage(QWidget):
    status_message = Signal(str, str)  # icon state, text

    def __init__(self, controller: ctl.RunController, parent=None):
        super().__init__(parent)
        self.c = controller
        self._pending_label = ""
        self._parent_run_id = None
        split = QSplitter(Qt.Horizontal)
        split.setHandleWidth(1)
        self.explorer = TestExplorer()
        self.explorer.setMinimumWidth(240)
        self.explorer.setMaximumWidth(440)
        split.addWidget(self.explorer)

        main = QWidget()
        main.setObjectName("Canvas")
        ml = QVBoxLayout(main)
        ml.setContentsMargins(20, 18, 20, 14)
        ml.setSpacing(12)

        # header + toolbar
        top = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        t = QLabel("Test run")
        t.setObjectName("PageTitle")
        self.subtitle = QLabel("")
        self.subtitle.setObjectName("Subtitle")
        titles.addWidget(t)
        titles.addWidget(self.subtitle)
        top.addLayout(titles, 1)

        seg = QHBoxLayout()
        seg.setSpacing(0)
        self.mode_group = QButtonGroup(self)
        self.btn_headless = QPushButton("Headless")
        self.btn_headed = QPushButton("Headed")
        for i, b in enumerate((self.btn_headless, self.btn_headed)):
            b.setObjectName("Segment")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.mode_group.addButton(b)
            seg.addWidget(b)
        self.btn_headless.setStyleSheet("border-top-left-radius: 6px; border-bottom-left-radius: 6px;")
        self.btn_headed.setStyleSheet("border-top-right-radius: 6px; border-bottom-right-radius: 6px;")
        self.btn_headless.setChecked(True)
        self.btn_headless.setToolTip("Run Chromium without a window (default)")
        self.btn_headed.setToolTip("Show the browser while UI tests run")
        top.addLayout(seg)
        top.addSpacing(8)
        self.btn_run = icon_button("Run tests", "play", "Primary", "accent.text")
        self.btn_stop = icon_button("Stop", "stop", "Danger", "fail")
        top.addWidget(self.btn_run)
        top.addWidget(self.btn_stop)
        ml.addLayout(top)

        # metric cards
        cards = QGridLayout()
        cards.setSpacing(12)
        self.card_pass = MetricCard("Passed", "pass")
        self.card_fail = MetricCard("Failed", "fail")
        self.card_skip = MetricCard("Skipped", "skip")
        self.card_time = MetricCard("Elapsed", "accent")
        for i, card in enumerate((self.card_pass, self.card_fail, self.card_skip, self.card_time)):
            cards.addWidget(card, 0, i)
        ml.addLayout(cards)

        # progress + status line
        prog = QHBoxLayout()
        self.progress = QProgressBar()
        self.progress.setTextVisible(False)
        self.progress_label = QLabel("0 / 0")
        self.progress_label.setObjectName("Muted")
        self.progress_label.setMinimumWidth(70)
        self.progress_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        prog.addWidget(self.progress, 1)
        prog.addWidget(self.progress_label)
        ml.addLayout(prog)
        self._anim = QPropertyAnimation(self.progress, b"value", self)
        self._anim.setDuration(140)

        status = QHBoxLayout()
        status.setSpacing(8)
        self.state_icon = StatusIcon(16)
        self.state_text = QLabel("Discovering tests…")
        self.state_text.setStyleSheet(f"color: {T['text.secondary']};")
        self.current = QLabel("")
        self.current.setObjectName("Muted")
        status.addWidget(self.state_icon)
        status.addWidget(self.state_text)
        status.addWidget(self.current, 1)
        self.btn_rerun = icon_button("Rerun failed", "refresh", None, "fail")
        self.btn_report = icon_button("Open HTML report", "external")
        status.addWidget(self.btn_rerun)
        status.addWidget(self.btn_report)
        ml.addLayout(status)

        # results / log
        self.tabs = QTabWidget()
        self.results = ResultsPanel()
        self.log = LogView()
        self.tabs.addTab(self.results, "Results")
        self.tabs.addTab(self.log, "Live log")
        ml.addWidget(self.tabs, 1)

        split.addWidget(main)
        split.setStretchFactor(1, 1)
        split.setSizes([300, 1100])
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(split)

        self._clock = QTimer(self, interval=250)
        self._clock.timeout.connect(self._tick)

        # wiring
        self.btn_run.clicked.connect(self.run)
        self.btn_stop.clicked.connect(self._stop_clicked)
        self.btn_rerun.clicked.connect(self.rerun_failed)
        self.btn_report.clicked.connect(self._open_report)
        self.explorer.selection_changed.connect(self._update_controls)
        c = self.c
        c.state_changed.connect(self._on_state)
        c.discovery_finished.connect(self._on_discovery)
        c.collection_changed.connect(self._on_collection)
        c.test_changed.connect(self._on_test)
        c.log_batch.connect(self.log.append)
        c.run_finished.connect(self._on_finished)
        self._reset_cards()
        self._update_controls()

    # ---------- actions ----------

    def run(self) -> None:
        ex = self.explorer
        headed = self.btn_headed.isChecked()
        if ex.preset in ("all", "smoke", "ui", "api"):
            request = RunRequest(ex.preset, headed=headed)
        else:
            label = self._pending_label or f"Custom selection ({len(ex.selected_nodeids())})"
            request = RunRequest("rerun" if self._parent_run_id else "custom", tuple(ex.selected_nodeids()), headed, self._parent_run_id, label)
        self.explorer.clear_results()
        error = self.c.start(request)
        if error:
            QMessageBox.warning(self, "Cannot start run", error)
            return
        self._pending_label, self._parent_run_id = "", None
        self.results.set_state(self.c.state, self.c.run_dir)
        self.log.reset(self.c.run_dir / "console.log")
        self.subtitle.setText(f"{request.title}  ·  {'Headed' if headed else 'Headless'}  ·  run {self.c.state.run_id}")
        self._reset_cards()
        self._clock.start()

    def rerun_failed(self) -> None:
        if not self.c.state:
            return
        self.prepare_rerun(self.c.state.failed_nodeids(), self.c.state.run_id, self.btn_headed.isChecked())

    def prepare_rerun(self, nodeids: list[str], parent_run_id: str, headed: bool) -> None:
        """Populate selection for a rerun; the user still presses Run."""
        missing = self.explorer.select_nodeids(nodeids)
        self._parent_run_id = parent_run_id
        self._pending_label = f"Rerun failed ({len(nodeids) - len(missing)}) of {parent_run_id}"
        (self.btn_headed if headed else self.btn_headless).setChecked(True)
        self.subtitle.setText(self._pending_label + "  ·  press Run tests")
        if missing:
            QMessageBox.information(self, "Some tests no longer exist", "Not collected anymore:\n\n" + "\n".join(missing))
        self._update_controls()

    def _stop_clicked(self) -> None:
        if self.c.ctl_state == ctl.STOPPING:
            answer = QMessageBox.question(
                self,
                "Force stop",
                "Terminate pytest and its browser processes now?\n\nThe current test is interrupted; the HTML report and trace may not be saved.",
            )
            if answer == QMessageBox.Yes:
                self.c.force_stop()
        else:
            self.c.request_stop()

    def _open_report(self) -> None:
        if self.c.run_dir and (self.c.run_dir / "report.html").exists():
            open_path(self.c.run_dir / "report.html")

    # ---------- controller events ----------

    def _on_discovery(self, ok: bool, message: str) -> None:
        if ok and self.c.discovered:
            self.explorer.set_cases(self.c.discovered.cases)
            if self.c.state is None:
                self.results.set_state(self.c.discovered, None)
        else:
            QMessageBox.critical(self, "Test discovery failed", message[-3000:])
        self._update_controls()

    def _on_collection(self) -> None:
        self.results.set_state(self.c.state, self.c.run_dir)
        self._update_progress()

    def _on_test(self, nodeid: str) -> None:
        self.results.refresh(nodeid)
        st = self.c.state
        if st and nodeid in st.results:
            r = st.results[nodeid]
            self.explorer.set_result(nodeid, r.status if r.status in agg.FINAL_STATUSES else None)
            if r.status == agg.RUNNING:
                case = st.cases.get(nodeid)
                self.current.setText(f"·  {case.name if case else nodeid}")
                self.current.setToolTip(nodeid)
        self._update_cards()
        self._update_progress()

    def _on_finished(self, summary: dict) -> None:
        self._clock.stop()
        self._tick()
        self.current.setText("")
        self._update_cards()
        self._update_progress()
        self.results.select_first_failed()

    def _on_state(self, state: str, message: str) -> None:
        if state in RUN_STYLE:
            name, tok, title = RUN_STYLE[state]
            s = self.c.last_summary
            done = f"  ·  {s['completed']}/{s['collected']} completed" if s else ""
            text = f"{title}  ·  {message}{done}"
        else:
            name, tok = {
                ctl.DISCOVERING: ("spinner", "accent"),
                ctl.DISCOVERY_ERROR: ("alert", "fail"),
                ctl.IDLE: ("dot", "neutral"),
                ctl.STARTING: ("spinner", "accent"),
                ctl.RUNNING: ("spinner", "accent"),
                ctl.STOPPING: ("pause", "skip"),
                ctl.FINALIZING: ("spinner", "accent"),
            }.get(state, ("dot", "neutral"))
            text = "Ready to run" if state == ctl.IDLE else message
        self.state_icon.set_icon(name, tok)
        self.state_text.setText(text)
        self.state_text.setStyleSheet(f"color: {T[tok] if state in RUN_STYLE or state == ctl.STOPPING else T['text.secondary']};")
        busy = state in (ctl.STARTING, ctl.FINALIZING, ctl.DISCOVERING)
        self.progress.setRange(0, 0 if busy and state != ctl.FINALIZING else max(self.progress.maximum(), 1))
        self.status_message.emit(name + ":" + tok, text)
        self._update_controls()
        if state not in (ctl.STARTING, ctl.RUNNING, ctl.STOPPING, ctl.FINALIZING, ctl.DISCOVERING):
            self._update_progress()

    # ---------- view updates ----------

    def _update_controls(self) -> None:
        state = self.c.ctl_state
        active = state in ctl.ACTIVE_STATES
        idle_ready = not active and state != ctl.DISCOVERING and self.c.discovered is not None
        n = len(self.explorer.selected_nodeids())
        self.btn_run.setEnabled(idle_ready and n > 0)
        self.btn_run.setText({ctl.STARTING: "Starting…", ctl.RUNNING: "Running…", ctl.STOPPING: "Stopping…", ctl.FINALIZING: "Saving results…"}.get(state, f"Run tests  ({n})" if n else "Run tests"))
        self.btn_stop.setEnabled(state in (ctl.STARTING, ctl.RUNNING, ctl.STOPPING))
        self.btn_stop.setText("Force stop…" if state == ctl.STOPPING else "Stop")
        has_ui = any(c.kind == "UI" for c in self.explorer.selected_cases())
        for b in (self.btn_headless, self.btn_headed):
            b.setEnabled(not active)
        self.btn_headed.setEnabled(not active and has_ui)
        if not has_ui:
            self.btn_headless.setChecked(True)
        self.explorer.set_locked(active)
        st = self.c.state
        failed = len(st.failed_nodeids()) if st and not active else 0
        self.btn_rerun.setVisible(failed > 0)
        self.btn_rerun.setText(f"Rerun failed ({failed})")
        has_report = bool(not active and self.c.run_dir and (self.c.run_dir / "report.html").exists())
        self.btn_report.setVisible(has_report)
        if not active and not self._pending_label and st is None:
            preset = {"all": "All tests", "smoke": "Smoke", "ui": "UI", "api": "API"}.get(self.explorer.preset, "Custom selection")
            self.subtitle.setText(f"{preset}  ·  {n} selected")

    def _reset_cards(self) -> None:
        for card in (self.card_pass, self.card_fail, self.card_skip):
            card.set_value("—")
        self.card_time.set_value("00:00")
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        self.progress_label.setText("0 / 0")

    def _update_cards(self) -> None:
        st = self.c.state
        if st is None:
            return
        counts = st.counts()
        h = agg.headline(counts)
        self.card_pass.set_value(str(h["passed"]), h["passed"] > 0)
        self.card_fail.set_value(str(h["failed"]), h["failed"] > 0, f"{counts['error']} error(s)" if counts["error"] else "")
        extra = f"{counts['xfailed']} xfail" if counts["xfailed"] else ""
        if h["xpassed"]:
            extra = (extra + "  ·  " if extra else "") + f"{h['xpassed']} xpass"
        self.card_skip.set_value(str(h["skipped"]), h["skipped"] > 0, extra)

    def _update_progress(self) -> None:
        st = self.c.state
        if st is None or st.collected == 0:
            if self.c.ctl_state not in (ctl.STARTING, ctl.DISCOVERING):
                self.progress.setRange(0, 1)
                self.progress.setValue(0)
            return
        if self.c.ctl_state in (ctl.STARTING,):
            return
        self.progress.setRange(0, st.collected)
        self._anim.stop()
        self._anim.setStartValue(self.progress.value())
        self._anim.setEndValue(st.completed)
        self._anim.start()
        self.progress_label.setText(f"{st.completed} / {st.collected}")

    def _tick(self) -> None:
        self.card_time.set_value(fmt_clock(self.c.elapsed_s()))

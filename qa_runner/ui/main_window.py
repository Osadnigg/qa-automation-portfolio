"""Shell: header, Runner/History navigation, footer status; close guard during an active run."""

from __future__ import annotations

import sys

from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from qa_runner import __version__, history
from qa_runner import controller as ctl
from qa_runner.commands import REPO_ROOT
from qa_runner.ui.components import StatusIcon, icon_button, open_path
from qa_runner.ui.history_page import HistoryPage
from qa_runner.ui.runner_page import RunnerPage
from qa_runner.ui.theme import T, icon


class MainWindow(QMainWindow):
    def __init__(self, controller: ctl.RunController):
        super().__init__()
        self.c = controller
        self.setWindowTitle("QA Test Runner")
        self.setWindowIcon(icon("app", "accent", 32))
        self.setMinimumSize(1024, 700)
        self.settings = QSettings("qa-automation-portfolio", "QA Test Runner")

        root = QWidget()
        root.setObjectName("Canvas")
        rl = QVBoxLayout(root)
        rl.setContentsMargins(0, 0, 0, 0)
        rl.setSpacing(0)

        # header 54
        header = QFrame()
        header.setObjectName("Header")
        header.setFixedHeight(54)
        hl = QHBoxLayout(header)
        hl.setContentsMargins(16, 0, 12, 0)
        logo = QLabel()
        logo.setPixmap(icon("app", "accent", 24).pixmap(24, 24))
        title = QLabel("QA Test Runner")
        title.setObjectName("AppTitle")
        sub = QLabel("pytest · Playwright")
        sub.setObjectName("AppSub")
        hl.addWidget(logo)
        hl.addSpacing(6)
        hl.addWidget(title)
        hl.addSpacing(10)
        hl.addWidget(sub)
        hl.addStretch()
        self.btn_refresh = icon_button("Refresh", "refresh", "Ghost")
        self.btn_refresh.setToolTip("Re-run test discovery")
        self.btn_more = icon_button("⋯", None, "Ghost")
        self.btn_more.setToolTip("More")
        menu = QMenu(self)
        menu.addAction("Open project folder", lambda: open_path(REPO_ROOT))
        menu.addAction("Open reports folder", self._open_runs)
        menu.addSeparator()
        menu.addAction("About", self._about)
        self.btn_more.setMenu(menu)
        self.btn_more.setStyleSheet("QPushButton::menu-indicator { image: none; width: 0; }")
        hl.addWidget(self.btn_refresh)
        hl.addWidget(self.btn_more)
        rl.addWidget(header)

        # nav 42
        nav = QFrame()
        nav.setObjectName("Nav")
        nav.setFixedHeight(42)
        nl = QHBoxLayout(nav)
        nl.setContentsMargins(12, 0, 16, 0)
        nl.setSpacing(0)
        self.nav_group = QButtonGroup(self)
        self.nav_runner = self._nav_button("Runner", "play")
        self.nav_history = self._nav_button("History", "history")
        nl.addWidget(self.nav_runner)
        nl.addWidget(self.nav_history)
        self.nav_running = StatusIcon(14)
        self.nav_running.hide()
        nl.addSpacing(8)
        nl.addWidget(self.nav_running)
        nl.addStretch()
        env = QLabel(f"Python {sys.version.split()[0]}  ·  Chromium")
        env.setObjectName("Muted")
        nl.addWidget(env)
        rl.addWidget(nav)

        # pages
        self.stack = QStackedWidget()
        self.runner = RunnerPage(controller)
        self.history = HistoryPage()
        self.stack.addWidget(self.runner)
        self.stack.addWidget(self.history)
        rl.addWidget(self.stack, 1)

        # footer 28
        footer = QFrame()
        footer.setObjectName("Footer")
        footer.setFixedHeight(28)
        fl = QHBoxLayout(footer)
        fl.setContentsMargins(14, 0, 14, 0)
        self.foot_icon = StatusIcon(12)
        self.foot_text = QLabel("Starting…")
        self.foot_count = QLabel("")
        reports = QPushButton("Open reports folder")
        reports.setObjectName("Ghost")
        reports.setStyleSheet(f"min-height: 22px; padding: 0 8px; font-size: 12px; color: {T['accent']};")
        reports.setCursor(Qt.PointingHandCursor)
        reports.clicked.connect(self._open_runs)
        fl.addWidget(self.foot_icon)
        fl.addWidget(self.foot_text)
        fl.addSpacing(12)
        fl.addWidget(self.foot_count)
        fl.addStretch()
        fl.addWidget(reports)
        rl.addWidget(footer)
        self.setCentralWidget(root)

        # wiring
        self.nav_runner.clicked.connect(lambda: self._show(0))
        self.nav_history.clicked.connect(lambda: self._show(1))
        self.btn_refresh.clicked.connect(self.c.discover)
        self.runner.status_message.connect(self._on_status)
        self.history.rerun_requested.connect(self._rerun_from_history)
        self.history.go_to_runner.connect(lambda: self._show(0))
        self.c.state_changed.connect(self._on_state)
        self.c.discovery_finished.connect(lambda ok, msg: self.foot_count.setText(msg if ok else "discovery failed"))
        self.c.run_finished.connect(lambda _s: self.history.reload(None))
        self._restore_geometry()

    def _nav_button(self, text: str, icon_name: str) -> QPushButton:
        b = QPushButton(f" {text}")
        b.setObjectName("NavButton")
        b.setIcon(icon(icon_name, "text.secondary"))
        b.setIconSize(QSize(14, 14))
        b.setCheckable(True)
        b.setFixedHeight(42)
        b.setCursor(Qt.PointingHandCursor)
        self.nav_group.addButton(b)
        if text == "Runner":
            b.setChecked(True)
        return b

    def _show(self, index: int) -> None:
        (self.nav_runner if index == 0 else self.nav_history).setChecked(True)
        if index == 1:
            self.history.reload(self.c.state.run_id if self.c.ctl_state in ctl.ACTIVE_STATES and self.c.state else None)
        self.stack.setCurrentIndex(index)

    def _rerun_from_history(self, nodeids: list, parent_run_id: str, headed: bool) -> None:
        if self.c.busy:
            QMessageBox.information(self, "Run in progress", "Wait for the active run to finish first.")
            return
        self._show(0)
        self.runner.prepare_rerun(nodeids, parent_run_id, headed)

    def _on_status(self, icon_spec: str, text: str) -> None:
        name, tok = icon_spec.split(":")
        self.foot_icon.set_icon(name, tok)
        self.foot_text.setText(text)

    def _on_state(self, state: str, _msg: str) -> None:
        active = state in ctl.ACTIVE_STATES
        self.nav_running.setVisible(active)
        if active:
            self.nav_running.set_icon("spinner", "accent")
        self.btn_refresh.setEnabled(not self.c.busy)

    def _open_runs(self) -> None:
        history.RUNS_DIR.mkdir(parents=True, exist_ok=True)
        open_path(history.RUNS_DIR)

    def _about(self) -> None:
        import pytest
        from PySide6 import __version__ as qt_version

        QMessageBox.about(
            self,
            "About QA Test Runner",
            f"QA Test Runner {__version__}\n\nDesktop shell over the pytest suite in this repository.\n"
            f"pytest runs in a separate process; results stream through a small pytest plugin (JSON Lines).\n\n"
            f"Python {sys.version.split()[0]}  ·  pytest {pytest.__version__}  ·  PySide6 {qt_version}",
        )

    # ---------- window state ----------

    def _restore_geometry(self) -> None:
        geo = self.settings.value("geometry")
        if geo is not None and self.restoreGeometry(geo) and self.screen() is not None:
            visible = any(s.availableGeometry().intersects(self.frameGeometry()) for s in self.screen().virtualSiblings())
            if visible:
                return
        self.resize(1440, 900)

    def closeEvent(self, event) -> None:
        if self.c.ctl_state in ctl.ACTIVE_STATES:
            box = QMessageBox(self)
            box.setWindowTitle("A run is in progress")
            box.setText("Tests are still running. Stop the run before closing?")
            keep = box.addButton("Keep app open", QMessageBox.RejectRole)
            stop = box.addButton("Stop and close", QMessageBox.AcceptRole)
            box.setDefaultButton(keep)
            box.exec()
            if box.clickedButton() is stop:
                self.c.run_finished.connect(lambda _s: self.close())
                if self.c.ctl_state == ctl.STOPPING:
                    self.c.force_stop()
                else:
                    self.c.request_stop()
            event.ignore()
            return
        self.settings.setValue("geometry", self.saveGeometry())
        super().closeEvent(event)

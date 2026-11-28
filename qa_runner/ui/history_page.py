"""History: saved runs table, read-only results/log of a past run, report / rerun / delete."""

from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSplitter,
    QStackedWidget,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qa_runner import aggregation as agg
from qa_runner import history
from qa_runner.run_state import RunState
from qa_runner.ui.components import fmt_duration, icon_button, open_path
from qa_runner.ui.log_view import LogView
from qa_runner.ui.results import ResultsPanel
from qa_runner.ui.theme import RUN_STYLE, T, icon, mono_font

COLS = ["Date / time", "Selection", "Mode", "Result", "Passed", "Failed", "Skipped", "Duration"]


def _local_time(run: dict) -> str:
    raw = run.get("created_at") or ""
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00")).astimezone()
        return dt.strftime("%b %d, %H:%M:%S")
    except ValueError:
        return raw


class HistoryModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.runs: list[dict] = []

    def set_runs(self, runs: list[dict]) -> None:
        self.beginResetModel()
        self.runs = runs
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.runs)

    def columnCount(self, parent=QModelIndex()):
        return len(COLS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return COLS[section]
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid():
            return None
        run = self.runs[index.row()]
        s = run.get("summary") or {}
        counts = agg.headline(s.get("counts", {})) if s else {}
        state = run.get("state") if s else "INCOMPLETE"
        col = index.column()
        if role == Qt.UserRole:
            return run
        if role == Qt.DisplayRole:
            if col == 0:
                return _local_time(run)
            if col == 1:
                return run.get("title", run.get("preset", ""))
            if col == 2:
                return "Headed" if run.get("headed") else "Headless"
            if col == 3:
                label = RUN_STYLE.get(state, ("", "", "Incomplete"))[2].replace("Run completed with failures", "Failed").replace("Run completed", "Passed")
                partial = f"  {s.get('completed', 0)}/{s.get('collected', 0)}" if s.get("partial") else ""
                return label + partial
            if col in (4, 5, 6):
                return str(counts.get(("passed", "failed", "skipped")[col - 4], 0)) if s else "—"
            if col == 7:
                return fmt_duration(s.get("elapsed_s")) if s else "—"
        if role == Qt.DecorationRole and col == 3:
            name, tok, _ = RUN_STYLE.get(state, ("alert", "skip", ""))
            return icon(name, tok)
        if role == Qt.ForegroundRole and col == 3:
            return QColor(T[RUN_STYLE.get(state, ("", "skip", ""))[1]])
        if role == Qt.ForegroundRole and col in (4, 5, 6) and s:
            key = ("passed", "failed", "skipped")[col - 4]
            if counts.get(key):
                return QColor(T[("pass", "fail", "skip")[col - 4]])
            return QColor(T["text.muted"])
        if role == Qt.TextAlignmentRole and col >= 4:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        if role == Qt.FontRole and col >= 4:
            return mono_font(12)
        return None


class HistoryPage(QWidget):
    rerun_requested = Signal(list, str, bool)  # nodeids, parent run id, headed
    go_to_runner = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Canvas")
        self.setAttribute(Qt.WA_StyledBackground, True)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(24, 20, 24, 16)
        lay.setSpacing(12)

        head = QHBoxLayout()
        titles = QVBoxLayout()
        titles.setSpacing(2)
        t = QLabel("Run history")
        t.setObjectName("PageTitle")
        self.sub = QLabel("Local runs saved in this repository")
        self.sub.setObjectName("Subtitle")
        titles.addWidget(t)
        titles.addWidget(self.sub)
        head.addLayout(titles, 1)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search date, selection, run id…")
        self.search.setClearButtonEnabled(True)
        self.search.setFixedWidth(260)
        self.status_filter = QComboBox()
        self.status_filter.addItems(["All results", "Passed", "Failed", "Cancelled", "Other"])
        self.btn_folder = icon_button("Open runs folder", "folder")
        head.addWidget(self.search)
        head.addWidget(self.status_filter)
        head.addWidget(self.btn_folder)
        lay.addLayout(head)

        self.stack = QStackedWidget()
        # empty state
        empty = QWidget()
        el = QVBoxLayout(empty)
        el.addStretch()
        ic = QLabel()
        ic.setPixmap(icon("history", "text.muted", 40).pixmap(40, 40))
        ic.setAlignment(Qt.AlignCenter)
        msg = QLabel("No runs yet")
        msg.setAlignment(Qt.AlignCenter)
        msg.setStyleSheet("font-size: 16px; font-weight: 600;")
        sub = QLabel("Run a test suite to save your first result.")
        sub.setObjectName("Muted")
        sub.setAlignment(Qt.AlignCenter)
        go = QPushButton("Go to runner")
        go.setObjectName("Primary")
        go.clicked.connect(self.go_to_runner.emit)
        for w in (ic, msg, sub):
            el.addWidget(w)
        el.addWidget(go, 0, Qt.AlignCenter)
        el.addStretch()
        self.stack.addWidget(empty)

        # table + detail
        body = QSplitter(Qt.Vertical)
        body.setHandleWidth(6)
        table_frame = QFrame()
        table_frame.setObjectName("Panel")
        tl = QVBoxLayout(table_frame)
        tl.setContentsMargins(1, 1, 1, 1)
        self.model = HistoryModel()
        self.table = QTableView()
        self.table.setModel(self.model)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setShowGrid(False)
        self.table.setIconSize(QSize(16, 16))
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        tl.addWidget(self.table)
        body.addWidget(table_frame)

        detail = QFrame()
        dl = QVBoxLayout(detail)
        dl.setContentsMargins(0, 6, 0, 0)
        actions = QHBoxLayout()
        self.detail_title = QLabel("Select a run")
        self.detail_title.setStyleSheet("font-size: 14px; font-weight: 600;")
        actions.addWidget(self.detail_title, 1)
        self.btn_report = icon_button("Open HTML report", "external")
        self.btn_rerun = icon_button("Rerun failed", "refresh", None, "fail")
        self.btn_open = icon_button("Open folder", "folder")
        self.btn_delete = icon_button("Delete run…", "trash", "Danger", "fail")
        for b in (self.btn_report, self.btn_rerun, self.btn_open, self.btn_delete):
            actions.addWidget(b)
        dl.addLayout(actions)
        self.tabs = QTabWidget()
        self.results = ResultsPanel()
        self.log = LogView()
        self.tabs.addTab(self.results, "Results")
        self.tabs.addTab(self.log, "Log")
        dl.addWidget(self.tabs, 1)
        body.addWidget(detail)
        body.setSizes([260, 520])
        self.stack.addWidget(body)
        lay.addWidget(self.stack, 1)

        self._all: list[dict] = []
        self._selected: dict | None = None
        self.table.selectionModel().currentRowChanged.connect(self._on_select)
        self.search.textChanged.connect(self._apply_filter)
        self.status_filter.currentIndexChanged.connect(self._apply_filter)
        self.btn_folder.clicked.connect(lambda: (history.RUNS_DIR.mkdir(parents=True, exist_ok=True), open_path(history.RUNS_DIR)))
        self.btn_report.clicked.connect(lambda: self._selected and open_path(Path(self._selected["dir"]) / "report.html"))
        self.btn_open.clicked.connect(lambda: self._selected and open_path(self._selected["dir"]))
        self.btn_rerun.clicked.connect(self._rerun)
        self.btn_delete.clicked.connect(self._delete)
        self._set_actions(None)

    # ---------- data ----------

    def reload(self, active_run_id: str | None = None) -> None:
        self._active = active_run_id
        self._all = history.list_runs()
        size_mb = history.runs_size_bytes() / 1_048_576
        self.sub.setText(f"Local runs saved in this repository  ·  {len(self._all)} runs  ·  {size_mb:.1f} MB")
        self._apply_filter()

    def _apply_filter(self) -> None:
        text = self.search.text().lower()
        want = self.status_filter.currentText()
        mapping = {"Passed": {agg.RUN_PASSED}, "Failed": {agg.RUN_FAILED}, "Cancelled": {agg.RUN_CANCELLED}}
        rows = []
        for run in self._all:
            hay = f"{_local_time(run)} {run.get('title', '')} {run.get('id', '')}".lower()
            if text and text not in hay:
                continue
            state = run.get("state")
            if want in mapping and state not in mapping[want]:
                continue
            if want == "Other" and state in {agg.RUN_PASSED, agg.RUN_FAILED, agg.RUN_CANCELLED}:
                continue
            rows.append(run)
        self.model.set_runs(rows)
        self.stack.setCurrentIndex(0 if not self._all else 1)
        self._set_actions(None)

    def _on_select(self, current, _prev) -> None:
        run = current.data(Qt.UserRole) if current.isValid() else None
        self._set_actions(run)
        if run is None:
            return
        run_dir = Path(run["dir"])
        s = run.get("summary")
        state = RunState.from_dict(s["state"]) if s and s.get("state") else RunState(run["id"])
        self.results.set_state(state, run_dir)
        self.log.load_file(run_dir / "console.log")
        status = RUN_STYLE.get(run.get("state"), ("", "", "Incomplete"))[2]
        self.detail_title.setText(f"{run.get('title', '')}  ·  {_local_time(run)}  ·  {status}")

    def _set_actions(self, run: dict | None) -> None:
        self._selected = run
        s = (run or {}).get("summary") or {}
        failed = len([1 for r in (s.get("state") or {}).get("results", {}).values() if r["status"] in (agg.FAILED, agg.ERROR)])
        self.btn_report.setEnabled(bool(run and (Path(run["dir"]) / "report.html").exists()))
        self.btn_rerun.setEnabled(failed > 0)
        self.btn_rerun.setText(f"Rerun failed ({failed})" if failed else "Rerun failed")
        self.btn_open.setEnabled(run is not None)
        self.btn_delete.setEnabled(run is not None and run.get("id") != getattr(self, "_active", None))
        if run is None:
            self.detail_title.setText("Select a run to view its results")
            self.results.set_state(None, None)
            self.log.reset(None)

    def _rerun(self) -> None:
        run = self._selected
        if not run or not run.get("summary"):
            return
        results = run["summary"]["state"]["results"]
        failed = [nid for nid, r in results.items() if r["status"] in (agg.FAILED, agg.ERROR)]
        self.rerun_requested.emit(failed, run["id"], bool(run.get("headed")))

    def _delete(self) -> None:
        run = self._selected
        if not run:
            return
        answer = QMessageBox.question(self, "Delete run", f"Delete run {run['id']} and all its files (report, log, screenshots)?\n\nThis cannot be undone.")
        if answer == QMessageBox.Yes:
            history.delete_run(run["id"])
            self.reload(getattr(self, "_active", None))

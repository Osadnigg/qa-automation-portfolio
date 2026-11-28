"""Results table (one row per test, keyed by nodeid) and the failure details panel.
Works for the live run and, read-only, for history."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import QAbstractTableModel, QModelIndex, QSize, QSortFilterProxyModel, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QGuiApplication, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QPushButton,
    QScrollArea,
    QSplitter,
    QTableView,
    QTabWidget,
    QVBoxLayout,
    QWidget,
)

from qa_runner import aggregation as agg
from qa_runner.artifacts import resolve_run_relative
from qa_runner.run_state import RunState
from qa_runner.ui.components import Spinner, StatusIcon, fmt_duration, icon_button, open_path
from qa_runner.ui.theme import STATUS_STYLE, T, mono_font, status_icon

COLS = ["Status", "Test", "Type", "Duration"]
FILTERS = [
    ("All", None),
    ("Failed", {agg.FAILED, agg.ERROR}),
    ("Passed", {agg.PASSED}),
    ("Skipped", {agg.SKIPPED, agg.XFAILED}),
    ("Not run", {agg.NOT_RUN, agg.INTERRUPTED, agg.QUEUED}),
    ("Other", {agg.XPASSED}),
]


class ResultsModel(QAbstractTableModel):
    def __init__(self):
        super().__init__()
        self.state: RunState | None = None
        self.ids: list[str] = []
        self._row: dict[str, int] = {}
        self._spinning = False

    def set_state(self, state: RunState | None) -> None:
        self.beginResetModel()
        self.state = state
        self.ids = list(state.results) if state else []
        self._row = {nid: i for i, nid in enumerate(self.ids)}
        self.endResetModel()
        self._update_spinner()

    def refresh(self, nodeid: str) -> None:
        if self.state is None:
            return
        if nodeid not in self._row:  # collection changed underneath
            self.set_state(self.state)
            return
        r = self._row[nodeid]
        self.dataChanged.emit(self.index(r, 0), self.index(r, len(COLS) - 1))
        self._update_spinner()

    def _update_spinner(self) -> None:
        running = self.state is not None and any(r.status == agg.RUNNING for r in self.state.results.values())
        if running and not self._spinning:
            Spinner.subscribe(self._spin)
        elif not running and self._spinning:
            Spinner.unsubscribe(self._spin)
        self._spinning = running

    def _spin(self) -> None:
        for nid, r in self.state.results.items():
            if r.status == agg.RUNNING:
                i = self._row.get(nid)
                if i is not None:
                    self.dataChanged.emit(self.index(i, 0), self.index(i, 0), [Qt.DecorationRole])

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.ids)

    def columnCount(self, parent=QModelIndex()):
        return len(COLS)

    def headerData(self, section, orientation, role=Qt.DisplayRole):
        if orientation == Qt.Horizontal and role == Qt.DisplayRole:
            return COLS[section]
        if orientation == Qt.Horizontal and role == Qt.TextAlignmentRole and section == 3:
            return int(Qt.AlignRight | Qt.AlignVCenter)
        return None

    def data(self, index, role=Qt.DisplayRole):
        if not index.isValid() or self.state is None:
            return None
        nid = self.ids[index.row()]
        res = self.state.results[nid]
        case = self.state.cases.get(nid)
        col = index.column()
        if role == Qt.UserRole:
            return nid
        if role == Qt.UserRole + 1:
            return res.status
        if col == 0:
            name, tok, label = STATUS_STYLE.get(res.status, ("dot", "neutral", res.status))
            if role == Qt.DisplayRole:
                return label
            if role == Qt.DecorationRole:
                if res.status == agg.RUNNING:
                    from qa_runner.ui.theme import icon_pixmap

                    return icon_pixmap("spinner", T["accent"], 16, Spinner.angle)
                return status_icon(res.status)
            if role == Qt.ForegroundRole:
                return QColor(T[tok]) if res.status not in (agg.QUEUED, agg.NOT_RUN) else QColor(T["text.muted"])
        elif col == 1:
            if role == Qt.DisplayRole:
                module = (case.path.split("/")[-1] if case and case.path else "")
                return f"{case.name if case else nid}   ·   {module}"
            if role == Qt.ToolTipRole:
                tip = nid
                if res.error_text:
                    tip += "\n\n" + res.error_text.strip().splitlines()[-1][:300]
                return tip
        elif col == 2:
            if role == Qt.DisplayRole:
                return case.kind if case else "-"
            if role == Qt.ForegroundRole:
                return QColor(T["text.secondary"])
        elif col == 3:
            if role == Qt.DisplayRole:
                return fmt_duration(res.duration_s)
            if role == Qt.TextAlignmentRole:
                return int(Qt.AlignRight | Qt.AlignVCenter)
            if role == Qt.FontRole:
                return mono_font(12)
            if role == Qt.ForegroundRole:
                return QColor(T["text.secondary"])
        return None


class ResultsFilter(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.statuses: set[str] | None = None
        self.text = ""

    def set_filter(self, statuses, text: str) -> None:
        self.statuses, self.text = statuses, text.lower()
        self.invalidateFilter()

    def filterAcceptsRow(self, row, parent):
        idx = self.sourceModel().index(row, 0, parent)
        if self.statuses is not None and idx.data(Qt.UserRole + 1) not in self.statuses:
            return False
        if self.text:
            nid = idx.data(Qt.UserRole) or ""
            return self.text in nid.lower()
        return True


class DetailsPanel(QFrame):
    closed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        self.state: RunState | None = None
        self.run_dir: Path | None = None
        self.nodeid: str | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(6)

        head = QHBoxLayout()
        self.status_icon = StatusIcon(16)
        self.title = QLabel("Select a test to see details")
        self.title.setStyleSheet("font-size: 14px; font-weight: 600;")
        self.title.setTextInteractionFlags(Qt.TextSelectableByMouse)
        head.addWidget(self.status_icon)
        head.addWidget(self.title, 1)
        self.btn_copy_id = icon_button("Copy node ID", "copy", "Ghost")
        self.btn_copy_err = icon_button("Copy error", "copy", "Ghost")
        self.btn_close = icon_button("", "x", "Ghost")
        self.btn_close.setToolTip("Close details")
        for b in (self.btn_copy_id, self.btn_copy_err, self.btn_close):
            head.addWidget(b)
        lay.addLayout(head)
        self.meta = QLabel("")
        self.meta.setObjectName("Mono")
        self.meta.setStyleSheet(f"color: {T['text.muted']};")
        lay.addWidget(self.meta)

        self.tabs = QTabWidget()
        self.overview = self._text_view()
        self.traceback = self._text_view()
        self.output = self._text_view()
        self.artifacts = QWidget()
        self._art_lay = QVBoxLayout(self.artifacts)
        self._art_lay.setContentsMargins(0, 8, 0, 0)
        art_scroll = QScrollArea()
        art_scroll.setWidgetResizable(True)
        art_scroll.setFrameShape(QFrame.NoFrame)
        art_scroll.setWidget(self.artifacts)
        self.tabs.addTab(self.overview, "Overview")
        self.tabs.addTab(self.traceback, "Traceback")
        self.tabs.addTab(self.output, "Captured output")
        self.tabs.addTab(art_scroll, "Artifacts")
        lay.addWidget(self.tabs, 1)

        self.btn_copy_id.clicked.connect(lambda: self.nodeid and QGuiApplication.clipboard().setText(self.nodeid))
        self.btn_copy_err.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.traceback.toPlainText()))
        self.btn_close.clicked.connect(self.closed.emit)

    @staticmethod
    def _text_view() -> QPlainTextEdit:
        v = QPlainTextEdit()
        v.setReadOnly(True)
        v.setFont(mono_font(12))
        v.setLineWrapMode(QPlainTextEdit.NoWrap)
        return v

    def show_test(self, state: RunState, run_dir: Path | None, nodeid: str) -> None:
        self.state, self.run_dir, self.nodeid = state, run_dir, nodeid
        res = state.results.get(nodeid)
        case = state.cases.get(nodeid)
        if res is None:
            return
        name, tok, label = STATUS_STYLE.get(res.status, ("dot", "neutral", res.status))
        self.status_icon.set_icon(name, tok)
        self.title.setText(f"{label}  ·  {case.name if case else nodeid}")
        loc = f"{case.path}:{case.line}" if case and case.line else (case.path if case else "")
        self.meta.setText(f"{case.kind if case else '-'}  ·  {fmt_duration(res.duration_s)}  ·  {loc}")

        lines = [f"Node ID     {nodeid}", f"Markers     {', '.join(case.markers) if case else '—'}", f"Location    {loc}", "", "Phases"]
        for p in res.phases:
            lines.append(f"  {p['phase']:<9} {p['outcome']:<8} {p['duration_s']:.3f}s" + ("  (xfail: " + str(p["wasxfail"]) + ")" if p.get("wasxfail") else ""))
        if not res.phases:
            lines.append("  not executed in this run")
        summary = res.error_text.strip().splitlines()[-1] if res.error_text else ""
        lines += ["", "Summary", "  " + (summary or ("Completed without errors" if res.status == agg.PASSED else res.status))]
        self.overview.setPlainText("\n".join(lines))

        failed = [p for p in res.phases if p.get("longrepr")]
        self.traceback.setPlainText(
            "\n\n".join(f"── {p['phase']} ({p['outcome']}) ──\n{p['longrepr']}" for p in failed) or "No traceback for this test."
        )
        sections = []
        for p in res.phases:
            for s in p.get("sections", []):
                if s.get("text", "").strip():
                    sections.append(f"── {s['name']} ──\n{s['text'].rstrip()}")
        self.output.setPlainText("\n\n".join(sections) or "No captured output.")
        self._show_artifacts(res.artifacts)
        self.btn_copy_err.setEnabled(bool(failed))
        if res.status in (agg.FAILED, agg.ERROR) and self.tabs.currentIndex() == 0:
            self.tabs.setCurrentIndex(1)

    def _show_artifacts(self, artifacts: list[dict]) -> None:
        while self._art_lay.count():
            w = self._art_lay.takeAt(0).widget()
            if w:
                w.deleteLater()
        if not artifacts or self.run_dir is None:
            msg = QLabel("No browser artifacts recorded for this test." if (self.state and self.nodeid and self.state.cases.get(self.nodeid) and self.state.cases[self.nodeid].kind == "UI") else "API tests have no browser artifacts.")
            msg.setObjectName("Muted")
            self._art_lay.addWidget(msg)
            self._art_lay.addStretch()
            return
        for art in artifacts:
            path = resolve_run_relative(self.run_dir, art["path"])
            row = QWidget()
            rl = QVBoxLayout(row)
            rl.setContentsMargins(0, 0, 0, 8)
            bar = QHBoxLayout()
            name = QLabel(f"{art['kind'].title()}  ·  {art['path'].split('/')[-1]}")
            name.setStyleSheet(f"color: {T['text.secondary']};")
            bar.addWidget(name)
            bar.addStretch()
            if path is None:
                missing = QLabel("file missing")
                missing.setObjectName("Muted")
                bar.addWidget(missing)
            elif art["kind"] == "trace":
                b = icon_button("Open trace", "external")
                b.clicked.connect(lambda _=False, p=path: subprocess.Popen([sys.executable, "-m", "playwright", "show-trace", str(p)]))
                bar.addWidget(b)
            else:
                b = icon_button("Open image", "image")
                b.clicked.connect(lambda _=False, p=path: open_path(p))
                bar.addWidget(b)
            if path is not None:
                f = icon_button("Open folder", "folder")
                f.clicked.connect(lambda _=False, p=path: open_path(p.parent))
                bar.addWidget(f)
            rl.addLayout(bar)
            if path is not None and art["kind"] == "screenshot":
                pm = QPixmap(str(path))
                if not pm.isNull():
                    img = QLabel()
                    img.setPixmap(pm.scaled(QSize(560, 320), Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    img.setStyleSheet(f"border: 1px solid {T['border']}; border-radius: 6px;")
                    img.setCursor(Qt.PointingHandCursor)
                    img.mousePressEvent = lambda _e, p=path: open_path(p)
                    rl.addWidget(img, 0, Qt.AlignLeft)
            self._art_lay.addWidget(row)
        self._art_lay.addStretch()


class ResultsPanel(QWidget):
    """Filter bar + results table + collapsible details. Bound to one RunState at a time."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.state: RunState | None = None
        self.run_dir: Path | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(8)

        bar = QHBoxLayout()
        self.filter = QComboBox()
        for label, _ in FILTERS:
            self.filter.addItem(label)
        self.filter.setFixedWidth(130)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search results…")
        self.search.setClearButtonEnabled(True)
        self.shown = QLabel("")
        self.shown.setObjectName("Muted")
        bar.addWidget(self.filter)
        bar.addWidget(self.search, 1)
        bar.addWidget(self.shown)
        lay.addLayout(bar)

        self.model = ResultsModel()
        self.proxy = ResultsFilter()
        self.proxy.setSourceModel(self.model)
        self.table = QTableView()
        self.table.setModel(self.proxy)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.verticalHeader().setVisible(False)
        self.table.verticalHeader().setDefaultSectionSize(36)
        self.table.setShowGrid(False)
        self.table.setSortingEnabled(False)
        self.table.setIconSize(QSize(16, 16))
        self.table.setWordWrap(False)
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.Fixed)
        hh.setSectionResizeMode(1, QHeaderView.Stretch)
        hh.setSectionResizeMode(2, QHeaderView.Fixed)
        hh.setSectionResizeMode(3, QHeaderView.Fixed)
        hh.resizeSection(0, 120)
        hh.resizeSection(2, 64)
        hh.resizeSection(3, 90)
        hh.setHighlightSections(False)
        table_frame = QFrame()
        table_frame.setObjectName("Panel")
        tf = QVBoxLayout(table_frame)
        tf.setContentsMargins(1, 1, 1, 1)
        tf.addWidget(self.table)

        self.details = DetailsPanel()
        self.details.setMinimumHeight(200)
        self.split = QSplitter(Qt.Vertical)
        self.split.setHandleWidth(6)
        self.split.addWidget(table_frame)
        self.split.addWidget(self.details)
        self.split.setStretchFactor(0, 3)
        self.split.setStretchFactor(1, 2)
        self.split.setCollapsible(0, False)
        self.details.hide()
        lay.addWidget(self.split, 1)

        self.filter.currentIndexChanged.connect(self._refilter)
        self.search.textChanged.connect(self._refilter)
        self.table.selectionModel().currentRowChanged.connect(self._on_select)
        self.details.closed.connect(self._close_details)

    def set_state(self, state: RunState | None, run_dir: Path | None) -> None:
        self.state, self.run_dir = state, run_dir
        self.model.set_state(state)
        self.details.hide()
        self._refilter()

    def refresh(self, nodeid: str) -> None:
        self.model.refresh(nodeid)
        if self.details.isVisible() and self.details.nodeid == nodeid and self.state:
            self.details.show_test(self.state, self.run_dir, nodeid)
        self._update_shown()

    def select_first_failed(self) -> None:
        if self.table.currentIndex().isValid() or self.state is None:
            return
        for row in range(self.proxy.rowCount()):
            idx = self.proxy.index(row, 0)
            if idx.data(Qt.UserRole + 1) in (agg.FAILED, agg.ERROR):
                self.table.setCurrentIndex(idx)
                self.table.scrollTo(idx, QAbstractItemView.PositionAtCenter)
                return

    def _refilter(self) -> None:
        self.proxy.set_filter(FILTERS[self.filter.currentIndex()][1], self.search.text())
        self._update_shown()

    def _update_shown(self) -> None:
        self.shown.setText(f"{self.proxy.rowCount()} shown / {self.model.rowCount()}")

    def _on_select(self, current, _previous) -> None:
        if not current.isValid() or self.state is None:
            return
        if not self.details.isVisible():
            self.details.show()
            total = self.split.height()
            self.split.setSizes([int(total * 0.45), int(total * 0.55)])
        self.details.show_test(self.state, self.run_dir, current.data(Qt.UserRole))
        QTimer.singleShot(0, lambda: self.table.scrollTo(current, QAbstractItemView.EnsureVisible))

    def _close_details(self) -> None:
        self.details.hide()
        self.table.clearSelection()
        self.table.setCurrentIndex(QModelIndex())

"""Test Explorer: tri-state tree folders -> files -> tests from real pytest collection, presets, search."""

from __future__ import annotations

from PySide6.QtCore import QSize, QSortFilterProxyModel, Qt, QTimer, Signal
from PySide6.QtGui import QStandardItem, QStandardItemModel
from PySide6.QtWidgets import QButtonGroup, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QTreeView, QVBoxLayout, QWidget

from qa_runner.run_state import TestCase
from qa_runner.ui.components import section_label
from qa_runner.ui.theme import icon, status_icon

NODE_ROLE = Qt.UserRole + 1
SEARCH_ROLE = Qt.UserRole + 2
LAST_CHECK_ROLE = Qt.UserRole + 3  # to ignore itemChanged caused by icon/data updates
PRESETS = [("all", "All"), ("smoke", "Smoke"), ("ui", "UI"), ("api", "API")]


class _Filter(QSortFilterProxyModel):
    def __init__(self):
        super().__init__()
        self.setRecursiveFilteringEnabled(True)
        self.setFilterCaseSensitivity(Qt.CaseInsensitive)
        self.setFilterRole(SEARCH_ROLE)


class TestExplorer(QWidget):
    selection_changed = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName("Sidebar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.cases: dict[str, TestCase] = {}
        self.leaves: dict[str, QStandardItem] = {}
        self.preset = "all"
        self._programmatic = False

        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 16, 14, 12)
        lay.setSpacing(10)
        lay.addWidget(section_label("Test explorer"))

        self.search = QLineEdit()
        self.search.setPlaceholderText("Search tests, files, markers…")
        self.search.setClearButtonEnabled(True)
        self.search.addAction(icon("search", "text.muted"), QLineEdit.LeadingPosition)
        lay.addWidget(self.search)
        self._debounce = QTimer(self, singleShot=True, interval=150)
        self._debounce.timeout.connect(self._apply_search)
        self.search.textChanged.connect(lambda _: self._debounce.start())

        chips = QGridLayout()
        chips.setSpacing(6)
        self.chip_group = QButtonGroup(self)
        self.chip_group.setExclusive(True)
        self.chips: dict[str, QPushButton] = {}
        for i, (key, label) in enumerate(PRESETS):
            b = QPushButton(label)
            b.setObjectName("Chip")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, k=key: self.apply_preset(k))
            self.chip_group.addButton(b)
            self.chips[key] = b
            chips.addWidget(b, 0, i)
        self.chips["all"].setChecked(True)
        lay.addLayout(chips)

        self.count_label = QLabel("Discovering tests…")
        self.count_label.setObjectName("Muted")
        lay.addWidget(self.count_label)

        self.model = QStandardItemModel(self)
        self.model.itemChanged.connect(self._on_item_changed)
        self.proxy = _Filter()
        self.proxy.setSourceModel(self.model)
        self.tree = QTreeView()
        self.tree.setModel(self.proxy)
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(16)
        self.tree.setUniformRowHeights(True)
        self.tree.setIconSize(QSize(16, 16))
        self.tree.setStyleSheet("QTreeView::item { min-height: 28px; }")
        lay.addWidget(self.tree, 1)

        foot = QHBoxLayout()
        self.btn_all = QPushButton("Select all")
        self.btn_clear = QPushButton("Clear")
        for b in (self.btn_all, self.btn_clear):
            b.setObjectName("Ghost")
            b.setCursor(Qt.PointingHandCursor)
            foot.addWidget(b)
        foot.addStretch()
        self.btn_all.clicked.connect(lambda: self._set_all(True))
        self.btn_clear.clicked.connect(lambda: self._set_all(False))
        lay.addLayout(foot)

    # ---------- building ----------

    def set_cases(self, cases: dict[str, TestCase]) -> None:
        previous = self.selected_nodeids() if self.preset == "custom" else None
        self.cases = dict(cases)
        self.leaves.clear()
        self._programmatic = True
        self.model.clear()
        folders: dict[tuple, QStandardItem] = {}
        root = self.model.invisibleRootItem()
        for nid, case in self.cases.items():
            parts = (case.path or nid.split("::")[0]).split("/")
            parent = root
            for depth in range(len(parts)):
                key = tuple(parts[: depth + 1])
                if key not in folders:
                    is_file = depth == len(parts) - 1
                    it = QStandardItem(icon("file" if is_file else "folder", "text.muted"), parts[depth])
                    it.setCheckable(True)
                    it.setEditable(False)
                    it.setData(" ".join(parts[: depth + 1]), SEARCH_ROLE)
                    parent.appendRow(it)
                    folders[key] = it
                parent = folders[key]
            leaf = QStandardItem(icon("test", "text.muted"), case.name)
            leaf.setCheckable(True)
            leaf.setEditable(False)
            leaf.setData(nid, NODE_ROLE)
            leaf.setData(f"{nid} {case.name} {' '.join(case.markers)}", SEARCH_ROLE)
            leaf.setToolTip(f"{nid}\nmarkers: {', '.join(case.markers) or '—'}" + (f"\nline {case.line}" if case.line else ""))
            leaf.setCheckState(Qt.Checked)
            parent.appendRow(leaf)
            self.leaves[nid] = leaf
        self._programmatic = False
        self.tree.expandToDepth(1)
        if previous is not None:
            self._check_only(set(previous) & set(self.leaves))
            self._set_preset_ui("custom")
        else:
            self.apply_preset(self.preset if self.preset != "custom" else "all")

    # ---------- selection ----------

    def apply_preset(self, preset: str) -> None:
        if preset == "all":
            wanted = set(self.cases)
        else:
            wanted = {nid for nid, c in self.cases.items() if preset in c.markers}
        self._check_only(wanted)
        self._set_preset_ui(preset)

    def preset_count(self, preset: str) -> int:
        return len(self.cases) if preset == "all" else sum(preset in c.markers for c in self.cases.values())

    def select_nodeids(self, nodeids: list[str]) -> list[str]:
        """Check exactly these tests (custom). Returns ids that are no longer collected."""
        present = set(nodeids) & set(self.leaves)
        self._check_only(present)
        self._set_preset_ui("custom")
        return [n for n in nodeids if n not in self.leaves]

    def selected_nodeids(self) -> list[str]:
        return [nid for nid, leaf in self.leaves.items() if leaf.checkState() == Qt.Checked]

    def selected_cases(self) -> list[TestCase]:
        return [self.cases[n] for n in self.selected_nodeids()]

    def set_locked(self, locked: bool) -> None:
        for w in (self.tree, self.btn_all, self.btn_clear, *self.chips.values()):
            w.setEnabled(not locked)

    def set_result(self, nodeid: str, status: str | None) -> None:
        leaf = self.leaves.get(nodeid)
        if leaf is not None:
            self._programmatic = True
            leaf.setIcon(status_icon(status) if status else icon("test", "text.muted"))
            self._programmatic = False

    def clear_results(self) -> None:
        self._programmatic = True
        for leaf in self.leaves.values():
            leaf.setIcon(icon("test", "text.muted"))
        self._programmatic = False

    # ---------- internals ----------

    def _check_only(self, wanted: set[str]) -> None:
        self._programmatic = True
        for nid, leaf in self.leaves.items():
            leaf.setCheckState(Qt.Checked if nid in wanted else Qt.Unchecked)
        self._sync_parents()
        self._programmatic = False
        self._update_count()
        self.selection_changed.emit()

    def _set_all(self, checked: bool) -> None:
        self._check_only(set(self.leaves) if checked else set())
        self._set_preset_ui("all" if checked else "custom")

    def _on_item_changed(self, item: QStandardItem) -> None:
        if self._programmatic or item.data(LAST_CHECK_ROLE) == item.checkState().value:
            return
        self._programmatic = True
        if item.data(NODE_ROLE) is None:
            # folder/file toggled: apply to all descendant leaves, visible or not
            state = Qt.Unchecked if item.checkState() == Qt.Unchecked else Qt.Checked
            self._set_descendants(item, state)
        self._sync_parents()
        self._programmatic = False
        self._set_preset_ui("custom")
        self._update_count()
        self.selection_changed.emit()

    def _sync_parents(self) -> None:
        """Folder/file check state = Checked / Unchecked / PartiallyChecked from leaves."""

        def walk(item: QStandardItem) -> tuple[int, int]:
            if item.data(NODE_ROLE) is not None:
                on = item.checkState() == Qt.Checked
                item.setData(item.checkState().value, LAST_CHECK_ROLE)
                return int(on), 1
            checked = total = 0
            for r in range(item.rowCount()):
                c, t = walk(item.child(r))
                checked, total = checked + c, total + t
            if item is not root:
                state = Qt.Checked if checked == total and total else Qt.Unchecked if checked == 0 else Qt.PartiallyChecked
                item.setCheckState(state)
                item.setData(state.value, LAST_CHECK_ROLE)
            return checked, total

        root = self.model.invisibleRootItem()
        walk(root)

    def _set_descendants(self, item: QStandardItem, state) -> None:
        for r in range(item.rowCount()):
            child = item.child(r)
            child.setCheckState(state)
            self._set_descendants(child, state)

    def _set_preset_ui(self, preset: str) -> None:
        self.preset = preset
        self.chip_group.setExclusive(False)
        for key, b in self.chips.items():
            b.setChecked(key == preset)
        self.chip_group.setExclusive(True)
        for key, label in PRESETS:
            self.chips[key].setText(f"{label}  {self.preset_count(key)}")
        self._update_count()

    def _update_count(self) -> None:
        n, total = len(self.selected_nodeids()), len(self.cases)
        preset = "Custom selection" if self.preset == "custom" else dict(PRESETS)[self.preset]
        note = "  ·  filter hides rows, selection kept" if self.search.text() else ""
        self.count_label.setText(f"{preset}  ·  {n} selected / {total}{note}")

    def _apply_search(self) -> None:
        text = self.search.text().strip()
        self.proxy.setFilterFixedString(text)
        if text:
            self.tree.expandAll()
        else:
            self.tree.collapseAll()
            self.tree.expandToDepth(1)
        self._update_count()

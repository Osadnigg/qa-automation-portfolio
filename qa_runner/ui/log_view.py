"""Live log: plain text, bounded, batched appends, follow mode that turns off when you scroll up."""

from __future__ import annotations

import html
from pathlib import Path

from PySide6.QtCore import QTimer
from PySide6.QtGui import QGuiApplication, QTextCursor
from PySide6.QtWidgets import QCheckBox, QComboBox, QHBoxLayout, QPlainTextEdit, QPushButton, QVBoxLayout, QWidget

from qa_runner.ui.components import icon_button, open_path
from qa_runner.ui.theme import T, mono_font

SOURCE_COLORS = {"runner": T["accent"], "stdout": T["text.muted"], "stderr": T["skip"]}
STATUS_COLORS = {"PASSED": T["pass"], "FAILED": T["fail"], "ERROR": T["fail"], "SKIPPED": T["skip"], "XFAILED": T["skip"]}


class LogView(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.log_file: Path | None = None
        self._pending: list[tuple[str, str, str]] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 8, 0, 0)
        lay.setSpacing(8)
        bar = QHBoxLayout()
        self.source = QComboBox()
        self.source.addItems(["All sources", "runner", "stdout", "stderr"])
        self.source.setFixedWidth(140)
        self.follow = QCheckBox("Follow")
        self.follow.setChecked(True)
        self.btn_copy = icon_button("Copy visible", "copy", "Ghost")
        self.btn_open = icon_button("Open full log", "external", "Ghost")
        self.btn_clear = QPushButton("Clear view")
        self.btn_clear.setObjectName("Ghost")
        bar.addWidget(self.source)
        bar.addWidget(self.follow)
        bar.addStretch()
        for b in (self.btn_copy, self.btn_open, self.btn_clear):
            bar.addWidget(b)
        lay.addLayout(bar)
        self.view = QPlainTextEdit()
        self.view.setReadOnly(True)
        self.view.setFont(mono_font(12))
        self.view.setMaximumBlockCount(10000)
        self.view.setLineWrapMode(QPlainTextEdit.NoWrap)
        lay.addWidget(self.view, 1)
        self._all: list[tuple[str, str, str]] = []

        self._flush = QTimer(self, interval=80)
        self._flush.timeout.connect(self._drain)
        self._flush.start()
        self.view.verticalScrollBar().valueChanged.connect(self._on_scroll)
        self.btn_copy.clicked.connect(lambda: QGuiApplication.clipboard().setText(self.view.toPlainText()))
        self.btn_open.clicked.connect(lambda: self.log_file and self.log_file.exists() and open_path(self.log_file))
        self.btn_clear.clicked.connect(self.view.clear)
        self.source.currentIndexChanged.connect(self._rerender)
        self.follow.toggled.connect(lambda on: on and self._scroll_end())

    def reset(self, log_file: Path | None) -> None:
        self.log_file = log_file
        self._all.clear()
        self._pending.clear()
        self.view.clear()
        self.btn_open.setEnabled(log_file is not None)

    def load_file(self, log_file: Path) -> None:
        """Show a saved console.log (history view)."""
        self.reset(log_file)
        try:
            text = log_file.read_text(encoding="utf-8", errors="replace")
        except OSError:
            text = ""
        for line in text.splitlines()[-10000:]:
            stamp, _, rest = line.partition(" ")
            src, _, msg = rest.partition("] ")
            self._pending.append((stamp, src.strip("["), msg))

    def append(self, lines: list[tuple[str, str, str]]) -> None:
        self._pending.extend(lines)

    def _accepts(self, source: str) -> bool:
        sel = self.source.currentText()
        return sel == "All sources" or sel == source

    def _fmt(self, stamp: str, source: str, text: str) -> str:
        color = SOURCE_COLORS.get(source, T["text.muted"])
        body = html.escape(text).replace(" ", "&nbsp;")
        if source == "runner":
            word = text.split(" ", 1)[0]
            if word in STATUS_COLORS:
                body = f'<span style="color:{STATUS_COLORS[word]}">{html.escape(word)}</span>' + html.escape(text[len(word):]).replace(" ", "&nbsp;")
        text_color = T["text"] if source != "stdout" else T["text.secondary"]
        label = html.escape(source).ljust(6).replace(" ", "&nbsp;")
        return (
            f'<span style="color:{T["text.disabled"]}">{stamp}</span>&nbsp;&nbsp;'
            f'<span style="color:{color}">{label}</span>&nbsp;&nbsp;<span style="color:{text_color}">{body}</span>'
        )

    def _drain(self) -> None:
        if not self._pending:
            return
        batch, self._pending = self._pending, []
        self._all.extend(batch)
        if len(self._all) > 20000:
            self._all = self._all[-10000:]
        shown = [self._fmt(*ln) for ln in batch if self._accepts(ln[1])]
        if shown:
            bar = self.view.verticalScrollBar()
            keep = bar.value()
            cursor = QTextCursor(self.view.document())
            cursor.movePosition(QTextCursor.End)
            for i, h in enumerate(shown):
                if not self.view.document().isEmpty() or i:
                    cursor.insertBlock()
                cursor.insertHtml(h)
            if self.follow.isChecked():
                self._scroll_end()
            else:
                bar.setValue(keep)

    def _rerender(self) -> None:
        self.view.clear()
        lines, self._all = self._all, []
        self._pending = lines + self._pending

    def _scroll_end(self) -> None:
        bar = self.view.verticalScrollBar()
        bar.setValue(bar.maximum())

    def _on_scroll(self, value: int) -> None:
        bar = self.view.verticalScrollBar()
        if value < bar.maximum() - 4 and self.follow.isChecked() and self.view.underMouse():
            self.follow.setChecked(False)

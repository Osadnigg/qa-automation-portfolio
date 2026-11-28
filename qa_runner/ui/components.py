"""Small reusable widgets: metric card, spinner-capable status icon, banner, helpers."""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, QTimer, QUrl
from PySide6.QtGui import QColor, QDesktopServices, QPainter
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from qa_runner.ui.theme import T, draw_icon, icon


class Spinner:
    """One shared rotation angle for every running indicator (one timer, not one per row)."""

    angle = 0.0
    _timer: QTimer | None = None
    _listeners: list = []

    @classmethod
    def subscribe(cls, callback) -> None:
        if callback not in cls._listeners:
            cls._listeners.append(callback)
        if cls._timer is None:
            cls._timer = QTimer()
            cls._timer.setInterval(60)
            cls._timer.timeout.connect(cls._tick)
        if not cls._timer.isActive():
            cls._timer.start()

    @classmethod
    def unsubscribe(cls, callback) -> None:
        if callback in cls._listeners:
            cls._listeners.remove(callback)
        if not cls._listeners and cls._timer is not None:
            cls._timer.stop()

    @classmethod
    def _tick(cls) -> None:
        cls.angle = (cls.angle + 22) % 360
        for cb in list(cls._listeners):
            cb()


class StatusIcon(QWidget):
    def __init__(self, size: int = 16, parent=None):
        super().__init__(parent)
        self._name, self._color = "dot", T["neutral"]
        self.setFixedSize(size, size)

    def set_icon(self, name: str, token: str) -> None:
        self._name, self._color = name, T.get(token, token)
        if name == "spinner":
            Spinner.subscribe(self.update)
        else:
            Spinner.unsubscribe(self.update)
        self.update()

    def hideEvent(self, e):
        Spinner.unsubscribe(self.update)
        super().hideEvent(e)

    def showEvent(self, e):
        if self._name == "spinner":
            Spinner.subscribe(self.update)
        super().showEvent(e)

    def paintEvent(self, e):
        p = QPainter(self)
        draw_icon(p, self._name, QColor(self._color), QRectF(0, 0, self.width(), self.height()), Spinner.angle)
        p.end()


class MetricCard(QFrame):
    def __init__(self, label: str, token: str = "text", parent=None):
        super().__init__(parent)
        self.setObjectName("Card")
        self.setMinimumHeight(82)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 12, 16, 12)
        lay.setSpacing(2)
        top = QHBoxLayout()
        top.setSpacing(6)
        self.dot = QLabel()
        self.dot.setFixedSize(8, 8)
        self.dot.setStyleSheet(f"background: {T.get(token, token)}; border-radius: 4px;")
        self.label = QLabel(label)
        self.label.setObjectName("CardLabel")
        top.addWidget(self.dot)
        top.addWidget(self.label)
        top.addStretch()
        self.value = QLabel("—")
        self.value.setObjectName("CardValue")
        self.extra = QLabel("")
        self.extra.setObjectName("Muted")
        lay.addLayout(top)
        lay.addWidget(self.value)
        lay.addWidget(self.extra)
        self._token = token

    def set_value(self, text: str, highlight: bool = False, extra: str = "") -> None:
        self.value.setText(text)
        color = T.get(self._token, self._token) if highlight else T["text"]
        self.value.setStyleSheet(f"color: {color};")
        self.extra.setText(extra)


def icon_button(text: str, icon_name: str | None = None, object_name: str | None = None, token: str = "text.secondary") -> QPushButton:
    b = QPushButton(text)
    if icon_name:
        b.setIcon(icon(icon_name, token))
        b.setIconSize(QSize(16, 16))
    if object_name:
        b.setObjectName(object_name)
    b.setCursor(Qt.PointingHandCursor)
    return b


def section_label(text: str) -> QLabel:
    lbl = QLabel(text.upper())
    lbl.setObjectName("SectionLabel")
    return lbl


def open_path(path) -> bool:
    return QDesktopServices.openUrl(QUrl.fromLocalFile(str(path)))


def fmt_duration(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    if seconds < 60:
        return f"{seconds:.2f}s" if seconds < 10 else f"{seconds:.1f}s"
    m, s = divmod(int(seconds), 60)
    return f"{m}m {s:02d}s"


def fmt_clock(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"

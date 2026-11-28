"""Design tokens, stylesheet and icons. Icons are drawn with QPainter (own geometry, no external assets)."""

from __future__ import annotations

from functools import lru_cache

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPalette, QPen, QPixmap

from qa_runner import aggregation as agg

T = {
    "bg.canvas": "#0D1016",
    "bg.sidebar": "#11151D",
    "bg.surface": "#151A23",
    "bg.raised": "#1B2230",
    "bg.selected": "#1C3048",
    "bg.log": "#0A0D12",
    "border": "#283243",
    "border.hover": "#40516A",
    "text": "#EEF2F8",
    "text.secondary": "#AAB5C7",
    "text.muted": "#8492A8",
    "text.disabled": "#637084",
    "accent": "#65A8FF",
    "accent.button": "#3B82F6",
    "accent.hover": "#78B5FF",
    "accent.text": "#071425",
    "pass": "#46D6A0",
    "fail": "#FF7185",
    "skip": "#F3C46A",
    "neutral": "#8492A8",
    "pass.bg": "#153329",
    "fail.bg": "#371F2A",
    "skip.bg": "#352D1C",
}

MONO = "Cascadia Mono"
UI_FONT = "Segoe UI"

STATUS_STYLE = {
    # status: (icon, color token, label)
    agg.PASSED: ("check", "pass", "Passed"),
    agg.FAILED: ("x", "fail", "Failed"),
    agg.ERROR: ("alert", "fail", "Error"),
    agg.SKIPPED: ("minus", "skip", "Skipped"),
    agg.XFAILED: ("minus", "skip", "XFail"),
    agg.XPASSED: ("alert", "skip", "XPass"),
    agg.QUEUED: ("dot", "neutral", "Queued"),
    agg.RUNNING: ("spinner", "accent", "Running"),
    agg.NOT_RUN: ("dot", "neutral", "Not run"),
    agg.INTERRUPTED: ("pause", "skip", "Interrupted"),
}

RUN_STYLE = {
    agg.RUN_PASSED: ("check", "pass", "Run completed"),
    agg.RUN_FAILED: ("x", "fail", "Run completed with failures"),
    agg.RUN_CANCELLED: ("pause", "skip", "Run cancelled"),
    agg.RUN_EMPTY: ("dot", "neutral", "No tests collected"),
    agg.RUN_INFRA_ERROR: ("alert", "fail", "Could not complete run"),
}


def mono_font(size: int = 12) -> QFont:
    f = QFont(MONO)
    f.setStyleHint(QFont.Monospace)
    f.setFamilies([MONO, "Consolas", "monospace"])
    f.setPixelSize(size)
    return f


def ui_font(size: int = 13, weight: QFont.Weight = QFont.Normal) -> QFont:
    f = QFont(UI_FONT)
    f.setPixelSize(size)
    f.setWeight(weight)
    return f


# ---------- icons ----------

def _pen(color: QColor, w: float) -> QPen:
    pen = QPen(color, w)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    return pen


def draw_icon(p: QPainter, name: str, color: QColor, r: QRectF, angle: float = 0.0) -> None:
    """Draw a 16-unit icon scaled into rect r."""
    p.save()
    p.translate(r.topLeft())
    s = r.width() / 16.0
    p.scale(s, s)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(_pen(color, 1.6))
    p.setBrush(Qt.NoBrush)
    if name in ("check", "x", "minus", "alert", "pause"):
        p.drawEllipse(QRectF(1.5, 1.5, 13, 13))
    if name == "tick":
        p.setPen(_pen(color, 2.2))
        path = QPainterPath(QPointF(3.5, 8.4))
        path.lineTo(6.6, 11.4)
        path.lineTo(12.5, 4.8)
        p.drawPath(path)
    elif name == "search":
        p.drawEllipse(QRectF(2.5, 2.5, 8.5, 8.5))
        p.drawLine(QPointF(9.8, 9.8), QPointF(13.5, 13.5))
    elif name == "dash":
        p.setPen(_pen(color, 2.2))
        p.drawLine(QPointF(4, 8), QPointF(12, 8))
    elif name == "check":
        path = QPainterPath(QPointF(5, 8.2))
        path.lineTo(7.2, 10.3)
        path.lineTo(11, 6)
        p.drawPath(path)
    elif name == "x":
        p.drawLine(QPointF(5.6, 5.6), QPointF(10.4, 10.4))
        p.drawLine(QPointF(10.4, 5.6), QPointF(5.6, 10.4))
    elif name == "minus":
        p.drawLine(QPointF(5, 8), QPointF(11, 8))
    elif name == "alert":
        p.drawLine(QPointF(8, 4.8), QPointF(8, 8.8))
        p.drawPoint(QPointF(8, 11.2))
    elif name == "pause":
        p.drawLine(QPointF(6.6, 5.5), QPointF(6.6, 10.5))
        p.drawLine(QPointF(9.4, 5.5), QPointF(9.4, 10.5))
    elif name == "dot":
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawEllipse(QRectF(5, 5, 6, 6))
    elif name == "spinner":
        p.translate(8, 8)
        p.rotate(angle)
        p.setPen(_pen(QColor(color.red(), color.green(), color.blue(), 60), 1.8))
        p.drawEllipse(QRectF(-6, -6, 12, 12))
        p.setPen(_pen(color, 1.8))
        p.drawArc(QRectF(-6, -6, 12, 12), 90 * 16, -110 * 16)
    elif name == "play":
        path = QPainterPath(QPointF(5, 3.5))
        path.lineTo(12.5, 8)
        path.lineTo(5, 12.5)
        path.closeSubpath()
        p.setBrush(color)
        p.setPen(_pen(color, 1.2))
        p.drawPath(path)
    elif name == "stop":
        p.setBrush(color)
        p.setPen(Qt.NoPen)
        p.drawRoundedRect(QRectF(4, 4, 8, 8), 1.5, 1.5)
    elif name == "folder":
        path = QPainterPath(QPointF(1.8, 4))
        path.lineTo(6, 4)
        path.lineTo(7.5, 5.5)
        path.lineTo(14.2, 5.5)
        path.lineTo(14.2, 12.5)
        path.lineTo(1.8, 12.5)
        path.closeSubpath()
        p.drawPath(path)
    elif name == "file":
        path = QPainterPath(QPointF(3.5, 1.8))
        path.lineTo(9.5, 1.8)
        path.lineTo(12.5, 4.8)
        path.lineTo(12.5, 14.2)
        path.lineTo(3.5, 14.2)
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(QPointF(6, 8.5), QPointF(10, 8.5))
        p.drawLine(QPointF(6, 11), QPointF(9, 11))
    elif name == "test":
        p.drawLine(QPointF(3, 4.5), QPointF(5, 4.5))
        p.drawLine(QPointF(7, 4.5), QPointF(13, 4.5))
        p.drawLine(QPointF(3, 8), QPointF(5, 8))
        p.drawLine(QPointF(7, 8), QPointF(13, 8))
        p.drawLine(QPointF(3, 11.5), QPointF(5, 11.5))
        p.drawLine(QPointF(7, 11.5), QPointF(11, 11.5))
    elif name == "refresh":
        p.drawArc(QRectF(2.5, 2.5, 11, 11), 40 * 16, 280 * 16)
        path = QPainterPath(QPointF(13.2, 1.8))
        path.lineTo(13.2, 5.6)
        path.lineTo(9.4, 5.6)
        p.drawPath(path)
    elif name == "history":
        p.drawArc(QRectF(2, 2, 12, 12), 200 * 16, -300 * 16)
        p.drawLine(QPointF(8, 5), QPointF(8, 8.3))
        p.drawLine(QPointF(8, 8.3), QPointF(10.4, 9.8))
        p.drawLine(QPointF(1.6, 5), QPointF(2.6, 7.6))
    elif name == "terminal":
        p.drawRoundedRect(QRectF(1.8, 2.8, 12.4, 10.4), 1.8, 1.8)
        p.drawLine(QPointF(4.5, 6), QPointF(6.7, 8))
        p.drawLine(QPointF(6.7, 8), QPointF(4.5, 10))
        p.drawLine(QPointF(8.2, 10), QPointF(11.4, 10))
    elif name == "external":
        p.drawLine(QPointF(9, 2.5), QPointF(13.5, 2.5))
        p.drawLine(QPointF(13.5, 2.5), QPointF(13.5, 7))
        p.drawLine(QPointF(13.5, 2.5), QPointF(7.5, 8.5))
        path = QPainterPath(QPointF(11.5, 9.5))
        path.lineTo(11.5, 13.5)
        path.lineTo(2.5, 13.5)
        path.lineTo(2.5, 4.5)
        path.lineTo(6.5, 4.5)
        p.drawPath(path)
    elif name == "copy":
        p.drawRoundedRect(QRectF(5.5, 5.5, 8.5, 8.5), 1.5, 1.5)
        path = QPainterPath(QPointF(10.5, 3.5))
        path.lineTo(10.5, 2)
        path.lineTo(2, 2)
        path.lineTo(2, 10.5)
        path.lineTo(3.5, 10.5)
        p.drawPath(path)
    elif name == "trash":
        p.drawLine(QPointF(2.5, 4), QPointF(13.5, 4))
        p.drawLine(QPointF(6, 4), QPointF(6.6, 2))
        p.drawLine(QPointF(6.6, 2), QPointF(9.4, 2))
        p.drawLine(QPointF(9.4, 2), QPointF(10, 4))
        path = QPainterPath(QPointF(4, 4))
        path.lineTo(4.8, 14)
        path.lineTo(11.2, 14)
        path.lineTo(12, 4)
        p.drawPath(path)
    elif name == "image":
        p.drawRoundedRect(QRectF(1.8, 2.8, 12.4, 10.4), 1.8, 1.8)
        p.drawEllipse(QRectF(4.5, 5, 2.4, 2.4))
        path = QPainterPath(QPointF(2.5, 12))
        path.lineTo(6.5, 8.5)
        path.lineTo(9, 10.5)
        path.lineTo(11, 8.5)
        path.lineTo(14, 11.5)
        p.drawPath(path)
    elif name == "app":
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(T["accent.button"]))
        p.drawRoundedRect(QRectF(0.5, 0.5, 15, 15), 3.5, 3.5)
        p.setPen(_pen(QColor(T["accent.text"]), 1.8))
        path = QPainterPath(QPointF(4, 8.3))
        path.lineTo(6.6, 10.8)
        path.lineTo(12, 5.2)
        p.drawPath(path)
    p.restore()


@lru_cache(maxsize=256)
def icon_pixmap(name: str, color: str, size: int = 16, angle: float = 0.0) -> QPixmap:
    ratio = 2.0
    pm = QPixmap(int(size * ratio), int(size * ratio))
    pm.setDevicePixelRatio(ratio)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    draw_icon(p, name, QColor(color), QRectF(0, 0, size, size), angle)
    p.end()
    return pm


def icon(name: str, token_or_hex: str = "text.secondary", size: int = 16) -> QIcon:
    color = T.get(token_or_hex, token_or_hex)
    return QIcon(icon_pixmap(name, color, size))


def status_icon(status: str, size: int = 16) -> QIcon:
    name, tok, _ = STATUS_STYLE.get(status, ("dot", "neutral", status))
    return icon(name, tok, size)


# ---------- palette & stylesheet ----------

def apply_palette(app) -> None:
    pal = QPalette()
    pal.setColor(QPalette.Window, QColor(T["bg.canvas"]))
    pal.setColor(QPalette.WindowText, QColor(T["text"]))
    pal.setColor(QPalette.Base, QColor(T["bg.surface"]))
    pal.setColor(QPalette.AlternateBase, QColor(T["bg.raised"]))
    pal.setColor(QPalette.Text, QColor(T["text"]))
    pal.setColor(QPalette.Button, QColor(T["bg.raised"]))
    pal.setColor(QPalette.ButtonText, QColor(T["text"]))
    pal.setColor(QPalette.Highlight, QColor(T["bg.selected"]))
    pal.setColor(QPalette.HighlightedText, QColor(T["text"]))
    pal.setColor(QPalette.ToolTipBase, QColor(T["bg.raised"]))
    pal.setColor(QPalette.ToolTipText, QColor(T["text"]))
    pal.setColor(QPalette.PlaceholderText, QColor(T["text.muted"]))
    pal.setColor(QPalette.Link, QColor(T["accent"]))
    for role in (QPalette.WindowText, QPalette.Text, QPalette.ButtonText):
        pal.setColor(QPalette.Disabled, role, QColor(T["text.disabled"]))
    app.setPalette(pal)


def write_assets(folder) -> dict[str, str]:
    """QSS can only load images from files: render the checkbox marks once per start."""
    from pathlib import Path

    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    paths = {}
    for name in ("tick", "dash"):
        target = folder / f"{name}.png"
        icon_pixmap(name, T["accent.text"], 14).save(str(target))
        paths[name] = target.as_posix()
    return paths


def stylesheet(assets: dict[str, str] | None = None) -> str:
    c = T
    a = assets or {}
    tick = f"image: url({a['tick']});" if "tick" in a else ""
    dash = f"image: url({a['dash']});" if "dash" in a else ""
    return f"""
* {{ font-family: "{UI_FONT}"; font-size: 13px; color: {c['text']}; outline: none; }}
QMainWindow, #Canvas {{ background: {c['bg.canvas']}; }}
QToolTip {{ background: {c['bg.raised']}; color: {c['text']}; border: 1px solid {c['border']}; padding: 4px 6px; }}

#Header {{ background: {c['bg.canvas']}; border-bottom: 1px solid {c['border']}; }}
#AppTitle {{ font-size: 15px; font-weight: 600; }}
#AppSub, #Muted {{ color: {c['text.muted']}; font-size: 12px; }}
#Nav {{ background: {c['bg.canvas']}; border-bottom: 1px solid {c['border']}; }}
#NavButton {{ background: transparent; border: none; border-bottom: 2px solid transparent; padding: 0 14px; color: {c['text.secondary']}; font-size: 13px; font-weight: 500; }}
#NavButton:hover {{ color: {c['text']}; }}
#NavButton:checked {{ color: {c['text']}; border-bottom: 2px solid {c['accent']}; }}
#Footer {{ background: {c['bg.sidebar']}; border-top: 1px solid {c['border']}; }}
#Mono {{ font-family: "{MONO}", "Consolas", monospace; font-size: 12px; }}
#Footer QLabel {{ color: {c['text.secondary']}; font-size: 12px; }}

#Sidebar {{ background: {c['bg.sidebar']}; border-right: 1px solid {c['border']}; }}
#SectionLabel {{ color: {c['text.muted']}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
#PageTitle {{ font-size: 18px; font-weight: 600; }}
#Subtitle {{ color: {c['text.secondary']}; font-size: 12px; }}

QLineEdit, QComboBox {{ background: {c['bg.raised']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 0 10px; min-height: 32px; selection-background-color: {c['bg.selected']}; }}
QLineEdit:hover, QComboBox:hover {{ border-color: {c['border.hover']}; }}
QLineEdit:focus, QComboBox:focus {{ border-color: {c['accent']}; }}
QComboBox::drop-down {{ border: none; width: 22px; }}
QComboBox QAbstractItemView {{ background: {c['bg.raised']}; border: 1px solid {c['border']}; selection-background-color: {c['bg.selected']}; }}

QPushButton {{ background: {c['bg.raised']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 0 12px; min-height: 32px; color: {c['text']}; }}
QPushButton:hover {{ border-color: {c['border.hover']}; background: #202939; }}
QPushButton:pressed {{ background: {c['bg.selected']}; }}
QPushButton:focus {{ border-color: {c['accent']}; }}
QPushButton:disabled {{ color: {c['text.disabled']}; border-color: #1f2736; background: {c['bg.surface']}; }}
QPushButton#Primary {{ background: {c['accent.button']}; border: 1px solid {c['accent.button']}; color: {c['accent.text']}; font-weight: 600; min-height: 36px; padding: 0 18px; }}
QPushButton#Primary:hover {{ background: {c['accent.hover']}; border-color: {c['accent.hover']}; }}
QPushButton#Primary:disabled {{ background: #22324a; border-color: #22324a; color: {c['text.muted']}; }}
QPushButton#Danger {{ color: {c['fail']}; }}
QPushButton#Danger:disabled {{ color: {c['text.disabled']}; }}
QPushButton#Chip {{ min-height: 28px; padding: 0 12px; border-radius: 14px; font-size: 12px; color: {c['text.secondary']}; }}
QPushButton#Chip:checked {{ background: #17263a; border-color: {c['accent']}; color: {c['accent']}; font-weight: 600; }}
QPushButton#Segment {{ border-radius: 0; min-height: 32px; padding: 0 14px; color: {c['text.secondary']}; }}
QPushButton#Segment:checked {{ background: {c['bg.selected']}; color: {c['text']}; border-color: {c['accent']}; }}
QPushButton#Ghost {{ background: transparent; border: 1px solid transparent; color: {c['text.secondary']}; }}
QPushButton#Ghost:hover {{ background: {c['bg.raised']}; border-color: {c['border']}; color: {c['text']}; }}

#Card {{ background: {c['bg.surface']}; border: 1px solid {c['border']}; border-radius: 8px; }}
#CardLabel {{ color: {c['text.secondary']}; font-size: 12px; font-weight: 500; }}
#CardValue {{ font-size: 28px; font-weight: 600; }}
#Panel {{ background: {c['bg.surface']}; border: 1px solid {c['border']}; border-radius: 8px; }}
#Banner {{ border-radius: 8px; border: 1px solid {c['border']}; background: {c['bg.surface']}; }}

QProgressBar {{ background: {c['bg.raised']}; border: none; border-radius: 4px; max-height: 8px; min-height: 8px; }}
QProgressBar::chunk {{ background: {c['accent']}; border-radius: 4px; }}

QTreeView, QTableView {{ background: transparent; border: none; alternate-background-color: transparent; selection-background-color: {c['bg.selected']}; }}
QTreeView::item, QTableView::item {{ padding: 0 4px; border: none; }}
QTreeView::item:hover, QTableView::item:hover {{ background: {c['bg.raised']}; }}
QTreeView::item:selected, QTableView::item:selected {{ background: {c['bg.selected']}; color: {c['text']}; }}
QTreeView::indicator, QTableView::indicator {{ width: 14px; height: 14px; border: 1px solid {c['border.hover']}; border-radius: 4px; background: {c['bg.raised']}; }}
QTreeView::indicator:checked {{ background: {c['accent.button']}; border-color: {c['accent.button']}; {tick} }}
QTreeView::indicator:indeterminate {{ background: #2a4a72; border-color: {c['accent.button']}; {dash} }}
QHeaderView::section {{ background: {c['bg.surface']}; color: {c['text.muted']}; border: none; border-bottom: 1px solid {c['border']}; padding: 6px 8px; font-size: 12px; font-weight: 600; }}
QTableCornerButton::section {{ background: {c['bg.surface']}; border: none; }}

QTabWidget::pane {{ border: none; border-top: 1px solid {c['border']}; top: -1px; }}
QTabBar::tab {{ background: transparent; color: {c['text.secondary']}; padding: 8px 14px; border: none; border-bottom: 2px solid transparent; font-weight: 500; }}
QTabBar::tab:hover {{ color: {c['text']}; }}
QTabBar::tab:selected {{ color: {c['text']}; border-bottom: 2px solid {c['accent']}; }}

QPlainTextEdit {{ font-family: "{MONO}", "Consolas", monospace; font-size: 12px; background: {c['bg.log']}; border: 1px solid {c['border']}; border-radius: 6px; padding: 6px; selection-background-color: {c['bg.selected']}; }}
QCheckBox {{ color: {c['text.secondary']}; spacing: 6px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; border: 1px solid {c['border.hover']}; border-radius: 4px; background: {c['bg.raised']}; }}
QCheckBox::indicator:checked {{ background: {c['accent.button']}; border-color: {c['accent.button']}; {tick} }}

QSplitter::handle {{ background: {c['border']}; }}
QSplitter::handle:hover {{ background: {c['accent']}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2c3647; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {c['border.hover']}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2c3647; border-radius: 4px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: none; }}
QMenu {{ background: {c['bg.raised']}; border: 1px solid {c['border']}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 4px; }}
QMenu::item:selected {{ background: {c['bg.selected']}; }}
QMessageBox {{ background: {c['bg.surface']}; }}
"""

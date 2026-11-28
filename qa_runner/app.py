"""Entry point: dependency check, single-instance lock, theme, main window, first discovery."""

from __future__ import annotations

import sys
import tempfile
from pathlib import Path


def _missing_dependencies() -> list[str]:
    missing = []
    for module, pip_name in (("PySide6", "PySide6"), ("psutil", "psutil"), ("pytest_playwright", "pytest-playwright"), ("pytest_html", "pytest-html")):
        try:
            __import__(module)
        except ImportError:
            missing.append(pip_name)
    return missing


def main(argv: list[str] | None = None) -> int:
    missing = _missing_dependencies()
    if missing:
        print(
            "QA Test Runner is missing: " + ", ".join(missing) + "\n"
            "Install with:\n  python -m pip install -r requirements.txt -r requirements-gui.txt",
            file=sys.stderr,
        )
        return 2

    from PySide6.QtCore import QLockFile, QTimer
    from PySide6.QtGui import QFont
    from PySide6.QtWidgets import QApplication, QMessageBox

    from qa_runner import history
    from qa_runner.controller import RunController
    from qa_runner.ui.main_window import MainWindow
    from qa_runner.ui.theme import UI_FONT, apply_palette, stylesheet, write_assets

    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("QA Test Runner")
    app.setStyle("Fusion")
    font = QFont(UI_FONT)
    font.setPixelSize(13)
    app.setFont(font)
    apply_palette(app)
    assets = write_assets(Path(tempfile.gettempdir()) / "qa-test-runner-assets")
    app.setStyleSheet(stylesheet(assets))

    history.RUNS_DIR.mkdir(parents=True, exist_ok=True)
    lock = QLockFile(str(history.RUNS_DIR / ".runner.lock"))
    lock.setStaleLockTime(0)
    if not lock.tryLock(100):
        QMessageBox.warning(None, "QA Test Runner", "QA Test Runner is already open for this repository.")
        return 1

    controller = RunController()
    window = MainWindow(controller)
    window.show()
    QTimer.singleShot(0, controller.discover)
    code = app.exec()
    lock.unlock()
    return code


if __name__ == "__main__":
    sys.exit(main())

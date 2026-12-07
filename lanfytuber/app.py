from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .ui.native_titlebar import apply_native_dark_titlebar
from .ui.theme import APP_STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Lanfytuber")
    app.setOrganizationName("GenshiStudio")
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    window.show()
    apply_native_dark_titlebar(window)

    return app.exec()

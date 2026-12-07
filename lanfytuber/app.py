from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .ui.theme import APP_STYLESHEET


def _try_apply_native_dark_titlebar(window: MainWindow) -> None:
    """Apply Windows title-bar styling without making it a startup dependency."""
    try:
        from .ui.native_titlebar import apply_native_dark_titlebar

        apply_native_dark_titlebar(window)
    except Exception:
        # Cosmetic feature only. Never block application startup.
        pass


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Lanfytuber")
    app.setOrganizationName("GenshiStudio")
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    window.show()
    _try_apply_native_dark_titlebar(window)

    return app.exec()

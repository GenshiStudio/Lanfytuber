from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtGui import QDragEnterEvent, QDropEvent
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
)


class ImageSlot(QFrame):
    """One character-image input with file picker and drag & drop."""

    pathSelected = Signal(str)

    SUPPORTED_SUFFIXES = {".png", ".webp"}

    def __init__(
        self,
        title: str,
        *,
        optional: bool = False,
        parent=None,
    ) -> None:
        super().__init__(parent)
        self._title = title

        self.setObjectName("imageSlot")
        self.setAcceptDrops(True)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 7, 8, 8)
        layout.setSpacing(5)

        caption = QLabel(title + (" · opcional" if optional else ""))
        layout.addWidget(caption)

        row = QHBoxLayout()
        row.setSpacing(6)

        self.path_edit = QLineEdit()
        self.path_edit.setReadOnly(True)
        self.path_edit.setPlaceholderText("Sin imagen")
        row.addWidget(self.path_edit, 1)

        self.choose_button = QPushButton("Elegir")
        self.choose_button.clicked.connect(self._choose_file)
        row.addWidget(self.choose_button)

        layout.addLayout(row)

    def path(self) -> str:
        return self.path_edit.property("fullPath") or ""

    def set_path(self, path: str) -> None:
        if not path:
            self.path_edit.clear()
            self.path_edit.setProperty("fullPath", "")
            self.path_edit.setToolTip("")
            return

        resolved = str(Path(path))
        self.path_edit.setText(Path(resolved).name)
        self.path_edit.setProperty("fullPath", resolved)
        self.path_edit.setToolTip(resolved)

    def _choose_file(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self,
            f"Elegir {self._title}",
            "",
            "Imágenes PNG/WebP (*.png *.webp);;Todos los archivos (*)",
        )
        if path:
            self.pathSelected.emit(path)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        path = self._first_supported_local_file(event)
        if path:
            self._set_drag_active(True)
            event.acceptProposedAction()
        else:
            event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._set_drag_active(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        self._set_drag_active(False)
        path = self._first_supported_local_file(event)
        if path:
            self.pathSelected.emit(path)
            event.acceptProposedAction()
        else:
            event.ignore()

    def _first_supported_local_file(self, event) -> str:
        mime = event.mimeData()
        if not mime.hasUrls():
            return ""

        for url in mime.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() in self.SUPPORTED_SUFFIXES:
                return str(path)

        return ""

    def _set_drag_active(self, active: bool) -> None:
        self.setProperty("dragActive", active)
        self.style().unpolish(self)
        self.style().polish(self)
        self.update()

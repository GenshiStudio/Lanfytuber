from __future__ import annotations

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class CharacterPreview(QWidget):
    """Lightweight preview that keeps image aspect ratio and transparency."""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._source_pixmap = QPixmap()

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.image_label = QLabel()
        self.image_label.setObjectName("previewPlaceholder")
        self.image_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.image_label.setText(
            "Vista previa del personaje\n\n"
            "Crea un clip y agrega imágenes para comenzar."
        )
        layout.addWidget(self.image_label)

    def set_image(self, path: str) -> bool:
        pixmap = QPixmap(path)
        if pixmap.isNull():
            return False

        self._source_pixmap = pixmap
        self.image_label.setText("")
        self.image_label.setToolTip(path)
        self._refresh_scaled()
        return True

    def clear(self) -> None:
        self._source_pixmap = QPixmap()
        self.image_label.clear()
        self.image_label.setToolTip("")
        self.image_label.setText(
            "Vista previa del personaje\n\n"
            "Crea un clip y agrega imágenes para comenzar."
        )

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._source_pixmap.isNull():
            QTimer.singleShot(0, self._refresh_scaled)

    def _refresh_scaled(self) -> None:
        if self._source_pixmap.isNull():
            return

        available = self.image_label.size()
        if available.width() <= 0 or available.height() <= 0:
            return

        scaled = self._source_pixmap.scaled(
            available,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        self.image_label.setPixmap(scaled)

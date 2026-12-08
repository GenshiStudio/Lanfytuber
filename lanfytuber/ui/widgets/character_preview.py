from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import Qt, QTimer
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class CharacterPreview(QWidget):
    """Lightweight preview with proportional scaling and bounded pixmap cache."""

    MAX_CACHE_BYTES = 256 * 1024 * 1024

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._source_pixmap = QPixmap()
        self._pixmap_cache: OrderedDict[str, tuple[QPixmap, int]] = OrderedDict()
        self._cache_bytes = 0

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
        pixmap = self._cached_pixmap(path)
        if pixmap is None:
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

    def clear_cache(self) -> None:
        self._pixmap_cache.clear()
        self._cache_bytes = 0

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._source_pixmap.isNull():
            QTimer.singleShot(0, self._refresh_scaled)

    def _cached_pixmap(self, path: str) -> QPixmap | None:
        cached = self._pixmap_cache.get(path)
        if cached is not None:
            pixmap, _ = cached
            self._pixmap_cache.move_to_end(path)
            return pixmap

        pixmap = QPixmap(path)
        if pixmap.isNull():
            return None

        estimated_bytes = max(1, pixmap.width() * pixmap.height() * 4)
        self._pixmap_cache[path] = (pixmap, estimated_bytes)
        self._cache_bytes += estimated_bytes

        self._trim_cache()
        return pixmap

    def _trim_cache(self) -> None:
        while (
            self._cache_bytes > self.MAX_CACHE_BYTES
            and len(self._pixmap_cache) > 1
        ):
            _, (_, size_bytes) = self._pixmap_cache.popitem(last=False)
            self._cache_bytes -= size_bytes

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

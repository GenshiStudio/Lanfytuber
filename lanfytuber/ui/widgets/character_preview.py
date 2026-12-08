from __future__ import annotations

from collections import OrderedDict

from PySide6.QtCore import QSize, Qt, QTimer
from PySide6.QtGui import QPainter, QPixmap
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget


class CharacterPreview(QWidget):
    """Cached preview with a movement-safe virtual floor."""

    MAX_CACHE_BYTES = 256 * 1024 * 1024

    # Permanent safe area. Keeping it stable prevents the character from
    # changing apparent size whenever a movement impulse starts or ends.
    SAFE_SIDE_RATIO = 0.08
    SAFE_TOP_RATIO = 0.06
    SAFE_BOTTOM_RATIO = 0.16

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._source_pixmap = QPixmap()
        self._pixmap_cache: OrderedDict[
            str,
            tuple[QPixmap, int],
        ] = OrderedDict()
        self._cache_bytes = 0

        self._scaled_pixmap = QPixmap()
        self._scaled_size = None

        self._scale_x = 1.0
        self._scale_y = 1.0
        self._rotation = 0.0
        self._offset_y = 0.0
        self._anchor = "base"

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        self.image_label = QLabel()
        self.image_label.setObjectName("previewPlaceholder")
        self.image_label.setAlignment(
            Qt.AlignmentFlag.AlignCenter
        )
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
        self._scaled_pixmap = QPixmap()
        self._scaled_size = None

        self.image_label.setText("")
        self.image_label.setToolTip(path)
        self._refresh_scaled()
        return True

    def set_transform(
        self,
        scale_x: float,
        scale_y: float,
        rotation: float,
        offset_y: float,
        anchor: str,
    ) -> None:
        self._scale_x = float(scale_x)
        self._scale_y = float(scale_y)
        self._rotation = float(rotation)
        self._offset_y = float(offset_y)
        self._anchor = (
            anchor
            if anchor in ("base", "center")
            else "base"
        )

        if not self._source_pixmap.isNull():
            self._refresh_scaled()

    def reset_transform(self) -> None:
        self.set_transform(
            1.0,
            1.0,
            0.0,
            0.0,
            "base",
        )

    def clear(self) -> None:
        self._source_pixmap = QPixmap()
        self._scaled_pixmap = QPixmap()
        self._scaled_size = None
        self.reset_transform()

        self.image_label.clear()
        self.image_label.setToolTip("")
        self.image_label.setText(
            "Vista previa del personaje\n\n"
            "Crea un clip y agrega imágenes para comenzar."
        )

    def clear_cache(self) -> None:
        self._pixmap_cache.clear()
        self._cache_bytes = 0
        self._scaled_pixmap = QPixmap()
        self._scaled_size = None

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        if not self._source_pixmap.isNull():
            self._scaled_pixmap = QPixmap()
            self._scaled_size = None
            QTimer.singleShot(
                0,
                self._refresh_scaled,
            )

    def _cached_pixmap(
        self,
        path: str,
    ) -> QPixmap | None:
        cached = self._pixmap_cache.get(path)
        if cached is not None:
            pixmap, _ = cached
            self._pixmap_cache.move_to_end(path)
            return pixmap

        pixmap = QPixmap(path)
        if pixmap.isNull():
            return None

        estimated_bytes = max(
            1,
            pixmap.width() * pixmap.height() * 4,
        )
        self._pixmap_cache[path] = (
            pixmap,
            estimated_bytes,
        )
        self._cache_bytes += estimated_bytes

        self._trim_cache()
        return pixmap

    def _trim_cache(self) -> None:
        while (
            self._cache_bytes > self.MAX_CACHE_BYTES
            and len(self._pixmap_cache) > 1
        ):
            _, (_, size_bytes) = (
                self._pixmap_cache.popitem(
                    last=False
                )
            )
            self._cache_bytes -= size_bytes

    def _base_scaled_pixmap(self) -> QPixmap:
        target = self._safe_target_size()

        if (
            not self._scaled_pixmap.isNull()
            and self._scaled_size == target
        ):
            return self._scaled_pixmap

        self._scaled_pixmap = (
            self._source_pixmap.scaled(
                target,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
        )
        self._scaled_size = target
        return self._scaled_pixmap

    def _safe_target_size(self) -> QSize:
        available = self.image_label.size()

        width = max(
            1,
            int(
                available.width()
                * (1.0 - (self.SAFE_SIDE_RATIO * 2.0))
            ),
        )
        height = max(
            1,
            int(
                available.height()
                * (
                    1.0
                    - self.SAFE_TOP_RATIO
                    - self.SAFE_BOTTOM_RATIO
                )
            ),
        )

        return QSize(width, height)

    def _refresh_scaled(self) -> None:
        if self._source_pixmap.isNull():
            return

        available = self.image_label.size()
        if (
            available.width() <= 0
            or available.height() <= 0
        ):
            return

        scaled = self._base_scaled_pixmap()
        if scaled.isNull():
            return

        canvas = QPixmap(available)
        canvas.fill(Qt.GlobalColor.transparent)

        x = (
            available.width() - scaled.width()
        ) / 2.0

        safe_top = (
            available.height()
            * self.SAFE_TOP_RATIO
        )
        floor_y = (
            available.height()
            * (1.0 - self.SAFE_BOTTOM_RATIO)
        )
        safe_height = floor_y - safe_top

        if self._anchor == "center":
            y = (
                safe_top
                + (safe_height - scaled.height()) / 2.0
            )
            anchor_y = y + scaled.height() / 2.0
        else:
            # Base mode is pinned to a virtual floor above the real widget
            # edge. Rotation/stretch may cross that floor without being
            # clipped by the preview boundary.
            y = floor_y - scaled.height()
            anchor_y = floor_y

        anchor_x = x + scaled.width() / 2.0

        offset_px = (
            self._offset_y * available.height()
        )

        painter = QPainter(canvas)
        painter.setRenderHint(
            QPainter.RenderHint.SmoothPixmapTransform,
            True,
        )
        painter.setRenderHint(
            QPainter.RenderHint.Antialiasing,
            True,
        )

        painter.translate(
            anchor_x,
            anchor_y + offset_px,
        )
        painter.rotate(self._rotation)
        painter.scale(
            self._scale_x,
            self._scale_y,
        )
        painter.translate(
            -anchor_x,
            -anchor_y,
        )
        painter.drawPixmap(
            int(round(x)),
            int(round(y)),
            scaled,
        )
        painter.end()

        self.image_label.setPixmap(canvas)

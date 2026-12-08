from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QBrush, QColor, QDragEnterEvent, QDragMoveEvent, QDropEvent
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QTreeWidget,
    QTreeWidgetItem,
)

from ...core.character_project import CharacterProject


class ClipOutliner(QTreeWidget):
    """Flat clip outliner: clips at root, frames one level below."""

    identitySelectionChanged = Signal(str, str)
    filesDropped = Signal(str, list)
    frameMoveRequested = Signal(str, str, int)

    ROLE_TYPE = Qt.ItemDataRole.UserRole
    ROLE_ID = Qt.ItemDataRole.UserRole + 1

    TYPE_CLIP = "clip"
    TYPE_FRAME = "frame"

    MODE_LABEL = {
        "none": "",
        "idle": "IDLE",
        "talk": "TALK",
    }

    MODE_COLOR = {
        "none": QColor("#1b1e22"),
        "idle": QColor("#382326"),
        "talk": QColor("#20372a"),
    }

    SUPPORTED_SUFFIXES = {".png", ".webp"}

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.setColumnCount(2)
        self.setHeaderLabels(["Clip / imagen", "Tiempo"])
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.header().setSectionResizeMode(1, QHeaderView.ResizeMode.ResizeToContents)

        self.setRootIsDecorated(True)
        self.setIndentation(16)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(True)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

        self.itemSelectionChanged.connect(self._emit_selection)

    def rebuild(
        self,
        project: CharacterProject,
        *,
        selected_type: str = "",
        selected_id: str = "",
    ) -> None:
        self.clear()

        selected_item: QTreeWidgetItem | None = None

        for clip in project.clips:
            label = f"📁  {clip.name}"
            mode_label = self.MODE_LABEL.get(clip.mode, "")
            if mode_label:
                label += f"   [{mode_label}]"

            clip_item = QTreeWidgetItem([label, ""])
            clip_item.setData(0, self.ROLE_TYPE, self.TYPE_CLIP)
            clip_item.setData(0, self.ROLE_ID, clip.id)
            clip_item.setToolTip(0, clip.name)

            color = self.MODE_COLOR.get(clip.mode, self.MODE_COLOR["none"])
            clip_item.setBackground(0, color)
            clip_item.setBackground(1, color)

            self.addTopLevelItem(clip_item)

            if selected_type == self.TYPE_CLIP and selected_id == clip.id:
                selected_item = clip_item

            for frame in clip.frames:
                frame_item = QTreeWidgetItem(
                    [f"🖼  {Path(frame.path).name}", f"{frame.duration_ms} ms"]
                )
                frame_item.setData(0, self.ROLE_TYPE, self.TYPE_FRAME)
                frame_item.setData(0, self.ROLE_ID, frame.id)
                frame_item.setToolTip(0, frame.path)
                clip_item.addChild(frame_item)

                if selected_type == self.TYPE_FRAME and selected_id == frame.id:
                    selected_item = frame_item

            clip_item.setExpanded(True)

        if selected_item is not None:
            self.setCurrentItem(selected_item)

    def selected_identity(self) -> tuple[str, str]:
        item = self.currentItem()
        if item is None:
            return "", ""
        return (
            str(item.data(0, self.ROLE_TYPE) or ""),
            str(item.data(0, self.ROLE_ID) or ""),
        )

    def selected_clip_id(self) -> str:
        item = self.currentItem()
        if item is None:
            return ""
        item_type = item.data(0, self.ROLE_TYPE)
        if item_type == self.TYPE_CLIP:
            return str(item.data(0, self.ROLE_ID) or "")
        if item_type == self.TYPE_FRAME and item.parent() is not None:
            return str(item.parent().data(0, self.ROLE_ID) or "")
        return ""

    def startDrag(self, supported_actions) -> None:
        item = self.currentItem()
        if item is None or item.data(0, self.ROLE_TYPE) != self.TYPE_FRAME:
            return
        super().startDrag(supported_actions)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        if self._has_supported_urls(event):
            event.acceptProposedAction()
            return

        if event.source() is self:
            item = self.currentItem()
            if item is not None and item.data(0, self.ROLE_TYPE) == self.TYPE_FRAME:
                event.acceptProposedAction()
                return

        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        if self._has_supported_urls(event) or event.source() is self:
            event.acceptProposedAction()
        else:
            event.ignore()

    def dropEvent(self, event: QDropEvent) -> None:
        target_item = self.itemAt(event.position().toPoint())

        if self._has_supported_urls(event):
            clip_id = self._clip_id_for_target(target_item) or self.selected_clip_id()
            if not clip_id:
                event.ignore()
                return

            paths = self._supported_paths(event)
            if paths:
                self.filesDropped.emit(clip_id, paths)
                event.acceptProposedAction()
            return

        if event.source() is self:
            source_item = self.currentItem()
            if (
                source_item is None
                or source_item.data(0, self.ROLE_TYPE) != self.TYPE_FRAME
            ):
                event.ignore()
                return

            target_clip_id = self._clip_id_for_target(target_item)
            if not target_clip_id:
                event.ignore()
                return

            frame_id = str(source_item.data(0, self.ROLE_ID) or "")
            target_index = self._target_frame_index(target_item)
            self.frameMoveRequested.emit(frame_id, target_clip_id, target_index)
            event.acceptProposedAction()
            return

        event.ignore()

    def _emit_selection(self) -> None:
        item_type, item_id = self.selected_identity()
        self.identitySelectionChanged.emit(item_type, item_id)

    def _clip_id_for_target(self, item: QTreeWidgetItem | None) -> str:
        if item is None:
            return ""

        item_type = item.data(0, self.ROLE_TYPE)
        if item_type == self.TYPE_CLIP:
            return str(item.data(0, self.ROLE_ID) or "")
        if item_type == self.TYPE_FRAME and item.parent() is not None:
            return str(item.parent().data(0, self.ROLE_ID) or "")
        return ""

    def _target_frame_index(self, item: QTreeWidgetItem | None) -> int:
        if item is None:
            return 10**9
        if item.data(0, self.ROLE_TYPE) == self.TYPE_CLIP:
            return item.childCount()
        parent = item.parent()
        if parent is None:
            return 10**9
        return parent.indexOfChild(item)

    def _has_supported_urls(self, event) -> bool:
        return bool(self._supported_paths(event))

    def _supported_paths(self, event) -> list[str]:
        mime = event.mimeData()
        if not mime.hasUrls():
            return []

        paths: list[str] = []
        for url in mime.urls():
            if not url.isLocalFile():
                continue
            path = Path(url.toLocalFile())
            if path.is_file() and path.suffix.lower() in self.SUPPORTED_SUFFIXES:
                paths.append(str(path))
        return paths

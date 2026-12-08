from __future__ import annotations

import re
from pathlib import Path

from PySide6.QtCore import QByteArray, QMimeData, QPoint, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QDrag,
    QDragEnterEvent,
    QDragMoveEvent,
    QDropEvent,
    QPainter,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractItemView,
    QHeaderView,
    QMenu,
    QStyle,
    QStyledItemDelegate,
    QStyleOptionViewItem,
    QTreeWidget,
    QTreeWidgetItem,
)

from ...core.character_project import CharacterProject


class _ModeSelectionDelegate(QStyledItemDelegate):
    """Paint selection without mutating tree items or using the OS accent."""

    COLORS = {
        "idle": QColor("#a83a45"),
        "talk": QColor("#318a52"),
        "none": QColor("#46505b"),
    }

    def __init__(self, mode_role: int, parent=None) -> None:
        super().__init__(parent)
        self._mode_role = mode_role

    def paint(self, painter, option, index) -> None:
        if not (option.state & QStyle.StateFlag.State_Selected):
            super().paint(painter, option, index)
            return

        mode_index = index.siblingAtColumn(0)
        mode = str(mode_index.data(self._mode_role) or "none")
        color = self.COLORS.get(mode, self.COLORS["none"])

        painter.save()
        painter.fillRect(option.rect, color)
        painter.restore()

        clean = QStyleOptionViewItem(option)
        self.initStyleOption(clean, index)
        clean.state &= ~QStyle.StateFlag.State_Selected
        clean.backgroundBrush = QBrush(Qt.BrushStyle.NoBrush)
        clean.palette.setColor(
            QPalette.ColorRole.Text,
            QColor("#ffffff"),
        )

        style = clean.widget.style() if clean.widget is not None else None
        if style is not None:
            style.drawControl(
                QStyle.ControlElement.CE_ItemViewItem,
                clean,
                painter,
                clean.widget,
            )
        else:
            super().paint(painter, clean, index)


class ClipOutliner(QTreeWidget):
    """Flat clip outliner: clips at root, frames one level below."""

    identitySelectionChanged = Signal(str, str)
    filesDropped = Signal(str, list)
    frameMoveRequested = Signal(str, str, int)
    clipMoveRequested = Signal(str, int)
    frameDurationEdited = Signal(str, int)
    clipRenameRequested = Signal(str, str)
    clipModeRequested = Signal(str, str)
    clipCyclesEdited = Signal(str, int)
    duplicateClipRequested = Signal(str)
    expansionChanged = Signal()
    deleteRequested = Signal()

    ROLE_TYPE = Qt.ItemDataRole.UserRole
    ROLE_ID = Qt.ItemDataRole.UserRole + 1
    ROLE_MODE = Qt.ItemDataRole.UserRole + 2
    ROLE_DURATION = Qt.ItemDataRole.UserRole + 3
    ROLE_CYCLES = Qt.ItemDataRole.UserRole + 4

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

    MODE_SELECTED_COLOR = {
        "none": QColor("#46505b"),
        "idle": QColor("#a83a45"),
        "talk": QColor("#318a52"),
    }

    SUPPORTED_SUFFIXES = {".png", ".webp"}
    MIME_FRAME_ID = "application/x-lanfytuber-frame-id"
    MIME_CLIP_ID = "application/x-lanfytuber-clip-id"

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.setColumnCount(2)
        self.setHeaderLabels(["▾  Clip / imagen", "Tiempo"])
        self.header().setSectionsClickable(True)
        self.header().sectionClicked.connect(self._header_section_clicked)
        self.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.header().setSectionResizeMode(
            1, QHeaderView.ResizeMode.ResizeToContents
        )

        self.setRootIsDecorated(True)
        self.setIndentation(16)
        self.setUniformRowHeights(True)
        self.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.viewport().setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)

        self._drop_highlight_item: QTreeWidgetItem | None = None
        self._drop_highlight_kind = ""
        self._drop_highlight_color = QColor("#79b8ff")
        self._expanded_state: dict[str, bool] = {}
        self.setItemDelegate(
            _ModeSelectionDelegate(self.ROLE_MODE, self)
        )

        # The OS/native selection is transparent. Lanfytuber changes the
        # actual row background instead, so there is only one highlight layer.
        palette = self.palette()
        transparent = QColor(0, 0, 0, 0)
        palette.setColor(QPalette.ColorRole.Highlight, transparent)
        palette.setColor(
            QPalette.ColorGroup.Inactive,
            QPalette.ColorRole.Highlight,
            transparent,
        )
        self.setPalette(palette)
        self.viewport().setPalette(palette)

        self.itemSelectionChanged.connect(self._emit_selection)
        self.itemChanged.connect(self._item_edited)
        self.itemExpanded.connect(self._store_expanded_item)
        self.itemCollapsed.connect(self._store_expanded_item)

    def rebuild(
        self,
        project: CharacterProject,
        *,
        selected_type: str = "",
        selected_id: str = "",
        expanded_state: dict[str, bool] | None = None,
    ) -> None:
        if expanded_state is None:
            self._remember_expanded_state()
        else:
            self._expanded_state = {
                str(key): bool(value)
                for key, value in expanded_state.items()
            }
        self.blockSignals(True)
        self.clear()

        selected_item: QTreeWidgetItem | None = None
        folder_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_DirIcon)
        image_icon = self.style().standardIcon(QStyle.StandardPixmap.SP_FileIcon)

        for clip in project.clips:
            mode_label = self.MODE_LABEL.get(clip.mode, "")
            clip_meta = (
                f"{mode_label}  {clip.cycles}×" if mode_label else ""
            )

            clip_item = QTreeWidgetItem([clip.name, clip_meta])
            clip_item.setIcon(0, folder_icon)
            clip_item.setData(0, self.ROLE_TYPE, self.TYPE_CLIP)
            clip_item.setData(0, self.ROLE_ID, clip.id)
            clip_item.setData(0, self.ROLE_MODE, clip.mode)
            clip_item.setData(1, self.ROLE_CYCLES, clip.cycles)
            clip_item.setToolTip(0, clip.name)
            clip_item.setFlags(clip_item.flags() | Qt.ItemFlag.ItemIsEditable)

            brush = QBrush(
                self.MODE_COLOR.get(clip.mode, self.MODE_COLOR["none"])
            )
            clip_item.setBackground(0, brush)
            clip_item.setBackground(1, brush)

            self.addTopLevelItem(clip_item)

            if selected_type == self.TYPE_CLIP and selected_id == clip.id:
                selected_item = clip_item

            for frame in clip.frames:
                frame_item = QTreeWidgetItem(
                    [Path(frame.path).name, f"{frame.duration_ms} ms"]
                )
                frame_item.setIcon(0, image_icon)
                frame_item.setData(0, self.ROLE_TYPE, self.TYPE_FRAME)
                frame_item.setData(0, self.ROLE_ID, frame.id)
                frame_item.setData(0, self.ROLE_MODE, clip.mode)
                frame_item.setData(1, self.ROLE_DURATION, frame.duration_ms)
                frame_item.setToolTip(0, frame.path)
                frame_item.setToolTip(
                    1,
                    "Doble clic para editar la duración.",
                )
                frame_item.setFlags(
                    frame_item.flags() | Qt.ItemFlag.ItemIsEditable
                )
                clip_item.addChild(frame_item)

                if (
                    selected_type == self.TYPE_FRAME
                    and selected_id == frame.id
                ):
                    selected_item = frame_item

            clip_item.setExpanded(
                self._expanded_state.get(clip.id, True)
            )

        if selected_item is not None:
            parent = selected_item.parent()
            if parent is not None and not parent.isExpanded():
                selected_item = parent
            self.setCurrentItem(selected_item)

        self.blockSignals(False)

        if selected_item is not None:
            self._emit_selection()

        self._sync_expansion_header()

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

    def mouseDoubleClickEvent(self, event) -> None:
        item = self.itemAt(event.position().toPoint())
        if item is None:
            super().mouseDoubleClickEvent(event)
            return

        column = self.columnAt(int(event.position().x()))
        item_type = item.data(0, self.ROLE_TYPE)

        if item_type == self.TYPE_CLIP and column == 0:
            self.editItem(item, 0)
            return

        if item_type == self.TYPE_CLIP and column == 1:
            mode = str(item.data(0, self.ROLE_MODE) or "none")
            if mode != "none":
                self.editItem(item, 1)
            return

        if item_type == self.TYPE_FRAME and column == 1:
            self.editItem(item, 1)
            return

        super().mouseDoubleClickEvent(event)

    def keyPressEvent(self, event) -> None:
        if event.key() == Qt.Key.Key_Delete:
            if self.currentItem() is not None:
                self.deleteRequested.emit()
                event.accept()
                return

        if (
            event.key() == Qt.Key.Key_D
            and event.modifiers() & Qt.KeyboardModifier.ShiftModifier
        ):
            item = self.currentItem()
            if (
                item is not None
                and item.data(0, self.ROLE_TYPE) == self.TYPE_CLIP
            ):
                clip_id = str(item.data(0, self.ROLE_ID) or "")
                if clip_id:
                    self.duplicateClipRequested.emit(clip_id)
                    event.accept()
                    return

        if event.key() == Qt.Key.Key_F2:
            item = self.currentItem()
            if item is not None:
                item_type = item.data(0, self.ROLE_TYPE)
                if item_type == self.TYPE_CLIP:
                    self.editItem(item, 0)
                elif item_type == self.TYPE_FRAME:
                    self.editItem(item, 1)
                event.accept()
                return

        super().keyPressEvent(event)

    def contextMenuEvent(self, event) -> None:
        item = self.itemAt(event.pos())
        if item is None:
            return

        item_type = item.data(0, self.ROLE_TYPE)
        if item_type != self.TYPE_CLIP:
            return

        clip_id = str(item.data(0, self.ROLE_ID) or "")
        current_mode = str(item.data(0, self.ROLE_MODE) or "none")

        menu = QMenu(self)

        rename_action = menu.addAction("Renombrar")
        rename_action.triggered.connect(lambda: self.editItem(item, 0))

        duplicate_action = menu.addAction("Duplicar")
        duplicate_action.setShortcut("Shift+D")
        duplicate_action.triggered.connect(
            lambda: self.duplicateClipRequested.emit(clip_id)
        )

        mode_menu = menu.addMenu("Modo")
        for mode, label in (
            ("none", "Sin modo"),
            ("idle", "Idle"),
            ("talk", "Talk"),
        ):
            action = mode_menu.addAction(label)
            action.setCheckable(True)
            action.setChecked(mode == current_mode)
            action.triggered.connect(
                lambda checked=False, value=mode: self.clipModeRequested.emit(
                    clip_id, value
                )
            )

        menu.exec(event.globalPos())

    def startDrag(self, supported_actions) -> None:
        """Start a model-owned drag without Qt mutating the tree."""
        item = self.currentItem()
        if item is None:
            return

        item_type = item.data(0, self.ROLE_TYPE)
        item_id = str(item.data(0, self.ROLE_ID) or "")
        if not item_id:
            return

        if item_type == self.TYPE_FRAME:
            mime_type = self.MIME_FRAME_ID
        elif item_type == self.TYPE_CLIP:
            mime_type = self.MIME_CLIP_ID
        else:
            return

        mime = QMimeData()
        mime.setData(
            mime_type,
            QByteArray(item_id.encode("utf-8")),
        )

        drag = QDrag(self)
        drag.setMimeData(mime)

        icon = item.icon(0)
        if not icon.isNull():
            drag.setPixmap(icon.pixmap(18, 18))

        drag.exec(Qt.DropAction.MoveAction)

    def dragEnterEvent(self, event: QDragEnterEvent) -> None:
        pos = event.position().toPoint()

        if self._has_supported_urls(event):
            self._update_external_drop_highlight(pos)
            event.acceptProposedAction()
            return

        if event.mimeData().hasFormat(self.MIME_CLIP_ID):
            target_index = self._clip_drop_target(pos)
            if target_index >= 0:
                event.setDropAction(Qt.DropAction.MoveAction)
                event.accept()
                return

        if event.mimeData().hasFormat(self.MIME_FRAME_ID):
            clip_id, _, _ = self._frame_drop_target(pos)
            if clip_id:
                event.setDropAction(Qt.DropAction.MoveAction)
                event.accept()
                return

        self._clear_drop_highlight()
        event.ignore()

    def dragMoveEvent(self, event: QDragMoveEvent) -> None:
        pos = event.position().toPoint()

        if self._has_supported_urls(event):
            self._update_external_drop_highlight(pos)
            event.acceptProposedAction()
            return

        if event.mimeData().hasFormat(self.MIME_CLIP_ID):
            target_index = self._clip_drop_target(pos)
            if target_index >= 0:
                event.setDropAction(Qt.DropAction.MoveAction)
                event.accept()
                return

        if event.mimeData().hasFormat(self.MIME_FRAME_ID):
            clip_id, _, _ = self._frame_drop_target(pos)
            if clip_id:
                event.setDropAction(Qt.DropAction.MoveAction)
                event.accept()
                return

        self._clear_drop_highlight()
        event.ignore()

    def dragLeaveEvent(self, event) -> None:
        self._clear_drop_highlight()
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent) -> None:
        target_item = self.itemAt(event.position().toPoint())

        if self._has_supported_urls(event):
            clip_id = self._clip_id_for_target(target_item)
            if not clip_id:
                self._clear_drop_highlight()
                event.ignore()
                return

            paths = self._supported_paths(event)
            if paths:
                self.filesDropped.emit(clip_id, paths)
                self._clear_drop_highlight()
                event.acceptProposedAction()
            return

        if event.mimeData().hasFormat(self.MIME_CLIP_ID):
            target_index = self._clip_drop_target(
                event.position().toPoint()
            )
            if target_index < 0:
                self._clear_drop_highlight()
                event.ignore()
                return

            raw_id = bytes(
                event.mimeData().data(self.MIME_CLIP_ID)
            ).decode("utf-8", errors="ignore")
            clip_id = raw_id.strip()
            if not clip_id:
                self._clear_drop_highlight()
                event.ignore()
                return

            self.clipMoveRequested.emit(
                clip_id,
                target_index,
            )

            self._clear_drop_highlight()
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
            return

        if event.mimeData().hasFormat(self.MIME_FRAME_ID):
            target_clip_id, target_index, _ = self._frame_drop_target(
                event.position().toPoint()
            )
            if not target_clip_id:
                self._clear_drop_highlight()
                event.ignore()
                return

            raw_id = bytes(
                event.mimeData().data(self.MIME_FRAME_ID)
            ).decode("utf-8", errors="ignore")
            frame_id = raw_id.strip()
            if not frame_id:
                self._clear_drop_highlight()
                event.ignore()
                return

            self.frameMoveRequested.emit(
                frame_id,
                target_clip_id,
                target_index,
            )

            self._clear_drop_highlight()
            event.setDropAction(Qt.DropAction.MoveAction)
            event.accept()
            return

        self._clear_drop_highlight()
        event.ignore()

    def _item_edited(self, item: QTreeWidgetItem, column: int) -> None:
        item_type = item.data(0, self.ROLE_TYPE)
        item_id = str(item.data(0, self.ROLE_ID) or "")
        if not item_id:
            return

        if item_type == self.TYPE_CLIP and column == 0:
            name = item.text(0).strip()
            if name:
                self.clipRenameRequested.emit(item_id, name)
            return

        if item_type == self.TYPE_CLIP and column == 1:
            mode = str(item.data(0, self.ROLE_MODE) or "none")
            match = re.search(r"\d+", item.text(1))
            if match and mode != "none":
                self.clipCyclesEdited.emit(item_id, int(match.group(0)))
            else:
                previous = int(item.data(1, self.ROLE_CYCLES) or 1)
                label = self.MODE_LABEL.get(mode, "")
                self.blockSignals(True)
                item.setText(
                    1,
                    f"{label}  {previous}×" if label else "",
                )
                self.blockSignals(False)
            return

        if item_type == self.TYPE_FRAME and column == 1:
            match = re.search(r"\d+", item.text(1))
            if match:
                self.frameDurationEdited.emit(
                    item_id,
                    int(match.group(0)),
                )
            else:
                previous = item.data(1, self.ROLE_DURATION)
                if previous is not None:
                    self.blockSignals(True)
                    item.setText(1, f"{int(previous)} ms")
                    self.blockSignals(False)

    def _emit_selection(self) -> None:
        item_type, item_id = self.selected_identity()
        self.identitySelectionChanged.emit(item_type, item_id)

    def all_clips_expanded(self) -> bool:
        if self.topLevelItemCount() == 0:
            return False
        return all(
            self.topLevelItem(index).isExpanded()
            for index in range(self.topLevelItemCount())
        )

    def set_all_clips_expanded(self, expanded: bool) -> None:
        self.blockSignals(True)
        try:
            for index in range(self.topLevelItemCount()):
                item = self.topLevelItem(index)
                clip_id = str(item.data(0, self.ROLE_ID) or "")
                item.setExpanded(expanded)
                if clip_id:
                    self._expanded_state[clip_id] = expanded
        finally:
            self.blockSignals(False)

        self._sync_expansion_header()
        self.viewport().update()
        self.expansionChanged.emit()

    def toggle_all_clips_expanded(self) -> bool:
        expanded = not self.all_clips_expanded()
        self.set_all_clips_expanded(expanded)
        return expanded

    def _header_section_clicked(self, section: int) -> None:
        if section == 0:
            self.toggle_all_clips_expanded()

    def _sync_expansion_header(self) -> None:
        marker = "▾" if self.all_clips_expanded() else "▸"
        self.headerItem().setText(0, f"{marker}  Clip / imagen")

    def expanded_state(self) -> dict[str, bool]:
        self._remember_expanded_state()
        return dict(self._expanded_state)

    def _remember_expanded_state(self) -> None:
        for index in range(self.topLevelItemCount()):
            item = self.topLevelItem(index)
            clip_id = str(item.data(0, self.ROLE_ID) or "")
            if clip_id:
                self._expanded_state[clip_id] = item.isExpanded()

    def _store_expanded_item(self, item: QTreeWidgetItem) -> None:
        if item.data(0, self.ROLE_TYPE) != self.TYPE_CLIP:
            return
        clip_id = str(item.data(0, self.ROLE_ID) or "")
        if clip_id:
            self._expanded_state[clip_id] = item.isExpanded()

        self._sync_expansion_header()
        self.expansionChanged.emit()

    def _clip_id_for_target(self, item: QTreeWidgetItem | None) -> str:
        if item is None:
            return ""

        item_type = item.data(0, self.ROLE_TYPE)
        if item_type == self.TYPE_CLIP:
            return str(item.data(0, self.ROLE_ID) or "")
        if item_type == self.TYPE_FRAME and item.parent() is not None:
            return str(item.parent().data(0, self.ROLE_ID) or "")
        return ""

    def _clip_drop_target(self, pos: QPoint) -> int:
        """Resolve a root-only clip insertion point and draw its marker."""
        item = self.itemAt(pos)

        if item is None:
            count = self.topLevelItemCount()
            if count == 0:
                self._clear_drop_highlight()
                return -1

            last_clip = self.topLevelItem(count - 1)
            anchor = self._last_visible_item(last_clip)
            rect = self.visualItemRect(anchor)

            if pos.y() >= rect.bottom():
                self._set_drop_highlight(anchor, "below")
                return count

            self._clear_drop_highlight()
            return -1

        if item.data(0, self.ROLE_TYPE) == self.TYPE_FRAME:
            clip_item = item.parent()
            if clip_item is None:
                self._clear_drop_highlight()
                return -1

            root_index = self.indexOfTopLevelItem(clip_item)
            anchor = self._last_visible_item(clip_item)
            self._set_drop_highlight(anchor, "below")
            return root_index + 1

        if item.data(0, self.ROLE_TYPE) != self.TYPE_CLIP:
            self._clear_drop_highlight()
            return -1

        root_index = self.indexOfTopLevelItem(item)
        rect = self.visualItemRect(item)

        if pos.y() < rect.center().y():
            self._set_drop_highlight(item, "above")
            return root_index

        anchor = self._last_visible_item(item)
        self._set_drop_highlight(anchor, "below")
        return root_index + 1

    @staticmethod
    def _last_visible_item(
        clip_item: QTreeWidgetItem,
    ) -> QTreeWidgetItem:
        if clip_item.isExpanded() and clip_item.childCount() > 0:
            return clip_item.child(clip_item.childCount() - 1)
        return clip_item

    def _frame_drop_target(
        self,
        pos: QPoint,
    ) -> tuple[str, int, str]:
        """Resolve model destination and matching visual marker."""
        item = self.itemAt(pos)
        if item is None:
            self._clear_drop_highlight()
            return "", 0, ""

        item_type = item.data(0, self.ROLE_TYPE)

        if item_type == self.TYPE_CLIP:
            clip_id = str(item.data(0, self.ROLE_ID) or "")
            self._set_drop_highlight(item, "on")
            return clip_id, item.childCount(), "on"

        if item_type != self.TYPE_FRAME or item.parent() is None:
            self._clear_drop_highlight()
            return "", 0, ""

        parent = item.parent()
        clip_id = str(parent.data(0, self.ROLE_ID) or "")
        rect = self.visualItemRect(item)

        if pos.y() < rect.center().y():
            index = parent.indexOfChild(item)
            kind = "above"
        else:
            index = parent.indexOfChild(item) + 1
            kind = "below"

        self._set_drop_highlight(item, kind)
        return clip_id, index, kind

    def _update_external_drop_highlight(self, pos: QPoint) -> None:
        item = self.itemAt(pos)
        if item is None:
            self._clear_drop_highlight()
            return

        item_type = item.data(0, self.ROLE_TYPE)
        if item_type == self.TYPE_CLIP:
            self._set_drop_highlight(item, "on")
            return

        if item_type == self.TYPE_FRAME and item.parent() is not None:
            self._set_drop_highlight(item.parent(), "on")
            return

        self._clear_drop_highlight()

    def _set_drop_highlight(
        self,
        item: QTreeWidgetItem,
        kind: str,
    ) -> None:
        if (
            self._drop_highlight_item is item
            and self._drop_highlight_kind == kind
        ):
            return

        self._drop_highlight_item = item
        self._drop_highlight_kind = kind
        self.viewport().update()

    def _clear_drop_highlight(self) -> None:
        if self._drop_highlight_item is None and not self._drop_highlight_kind:
            return

        self._drop_highlight_item = None
        self._drop_highlight_kind = ""
        self.viewport().update()

    def paintEvent(self, event) -> None:
        super().paintEvent(event)

        item = self._drop_highlight_item
        kind = self._drop_highlight_kind
        if item is None or not kind:
            return

        rect = self.visualItemRect(item)
        if not rect.isValid():
            return

        painter = QPainter(self.viewport())
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, False)

        if kind == "on":
            fill = QColor(self._drop_highlight_color)
            fill.setAlpha(48)
            painter.fillRect(rect, fill)

            pen = QPen(self._drop_highlight_color, 2)
            painter.setPen(pen)
            painter.drawRect(rect.adjusted(1, 1, -2, -2))
            return

        pen = QPen(self._drop_highlight_color, 3)
        painter.setPen(pen)

        y = rect.top() if kind == "above" else rect.bottom()
        left = rect.left() + 2
        right = self.viewport().width() - 3

        painter.drawLine(left, y, right, y)
        painter.drawLine(left, y - 3, left, y + 3)

    def apply_clip_move(
        self,
        clip_id: str,
        target_index: int,
    ) -> None:
        """Mirror a root clip reorder without rebuilding the tree."""
        source_index = -1

        for index in range(self.topLevelItemCount()):
            item = self.topLevelItem(index)
            if str(item.data(0, self.ROLE_ID) or "") == clip_id:
                source_index = index
                break

        if source_index < 0:
            return

        self.blockSignals(True)
        try:
            moved_item = self.takeTopLevelItem(source_index)
            if moved_item is None:
                return

            target_index = max(
                0,
                min(target_index, self.topLevelItemCount()),
            )
            self.insertTopLevelItem(target_index, moved_item)
            self.setCurrentItem(moved_item)
            self.scrollToItem(
                moved_item,
                QAbstractItemView.ScrollHint.EnsureVisible,
            )
        finally:
            self.blockSignals(False)

        self._remember_expanded_state()
        self.viewport().update()
        self._sync_expansion_header()

    def apply_frame_move(
        self,
        frame_id: str,
        target_clip_id: str,
        target_index: int,
    ) -> None:
        """Mirror a completed model move without rebuilding the tree."""
        source_item: QTreeWidgetItem | None = None
        target_clip_item: QTreeWidgetItem | None = None

        for top_index in range(self.topLevelItemCount()):
            clip_item = self.topLevelItem(top_index)
            if str(clip_item.data(0, self.ROLE_ID) or "") == target_clip_id:
                target_clip_item = clip_item

            for child_index in range(clip_item.childCount()):
                child = clip_item.child(child_index)
                if str(child.data(0, self.ROLE_ID) or "") == frame_id:
                    source_item = child

        if source_item is None or target_clip_item is None:
            return

        source_parent = source_item.parent()
        if source_parent is None:
            return

        source_index = source_parent.indexOfChild(source_item)

        self.blockSignals(True)
        try:
            moved_item = source_parent.takeChild(source_index)
            if moved_item is None:
                return

            target_index = max(
                0,
                min(target_index, target_clip_item.childCount()),
            )
            target_clip_item.insertChild(target_index, moved_item)
            target_clip_item.setExpanded(True)
            self.setCurrentItem(moved_item)
            self.scrollToItem(
                moved_item,
                QAbstractItemView.ScrollHint.EnsureVisible,
            )
        finally:
            self.blockSignals(False)

        self._emit_selection()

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
            if (
                path.is_file()
                and path.suffix.lower() in self.SUPPORTED_SUFFIXES
            ):
                paths.append(str(path))
        return paths

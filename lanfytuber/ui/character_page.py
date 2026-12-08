from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QToolButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from ..core.character_project import CharacterProject, CharacterProjectError
from .widgets.clip_outliner import ClipOutliner


class CharacterPage(QWidget):
    """Clip-based character editor."""

    previewRequested = Signal(str, str)
    previewCleared = Signal()
    statusChanged = Signal(str)

    MODE_VALUES = ("none", "idle", "talk")
    MODE_LABELS = ("Sin modo", "Idle", "Talk")

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.project = CharacterProject()
        self.current_project_path = ""

        self._build_ui()
        self._refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(2)

        self.add_clip_button = QToolButton()
        self.add_clip_button.setText("+ Clip")
        self.add_clip_button.setToolTip("Crear clip")

        self.add_images_button = QToolButton()
        self.add_images_button.setText("+ Img")
        self.add_images_button.setToolTip("Agregar imágenes al clip seleccionado")

        self.delete_button = QToolButton()
        self.delete_button.setText("×")
        self.delete_button.setToolTip("Eliminar selección")

        self.load_project_button = QToolButton()
        self.load_project_button.setText("Abrir")
        self.load_project_button.setToolTip("Cargar proyecto")

        self.save_project_button = QToolButton()
        self.save_project_button.setText("Guardar")
        self.save_project_button.setToolTip("Guardar proyecto")

        for button in (
            self.add_clip_button,
            self.add_images_button,
            self.delete_button,
            self.load_project_button,
            self.save_project_button,
        ):
            button.setProperty("outlinerTool", True)
            button.setAutoRaise(True)

        self.add_clip_button.clicked.connect(self._add_clip)
        self.add_images_button.clicked.connect(self._add_images)
        self.delete_button.clicked.connect(self._delete_selected)
        self.load_project_button.clicked.connect(self._load_project)
        self.save_project_button.clicked.connect(self._save_project)

        self.delete_button.setEnabled(False)

        toolbar.addWidget(self.add_clip_button)
        toolbar.addWidget(self.add_images_button)
        toolbar.addWidget(self.delete_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.load_project_button)
        toolbar.addWidget(self.save_project_button)
        layout.addLayout(toolbar)

        self.properties_stack = QStackedWidget()
        self.properties_stack.setFixedHeight(30)
        self.properties_stack.addWidget(self._empty_properties())
        self.properties_stack.addWidget(self._clip_properties())
        self.properties_stack.addWidget(self._frame_properties())
        layout.addWidget(self.properties_stack)
        self.properties_stack.setVisible(False)

        self.outliner = ClipOutliner()
        self.outliner.identitySelectionChanged.connect(self._selection_changed)
        self.outliner.filesDropped.connect(self._files_dropped)
        self.outliner.frameMoveRequested.connect(self._frame_move_requested)
        layout.addWidget(self.outliner, 1)

    def _empty_properties(self) -> QWidget:
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addStretch(1)
        return page

    def _clip_properties(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.clip_name_edit = QLineEdit()
        self.clip_name_edit.setPlaceholderText("Nombre del clip")
        self.clip_name_edit.editingFinished.connect(self._rename_selected_clip)

        self.clip_mode_combo = QComboBox()
        self.clip_mode_combo.addItems(self.MODE_LABELS)
        self.clip_mode_combo.currentIndexChanged.connect(self._clip_mode_changed)
        self.clip_mode_combo.setFixedWidth(92)

        layout.addWidget(self.clip_name_edit, 1)
        layout.addWidget(self.clip_mode_combo)
        return page

    def _frame_properties(self) -> QWidget:
        page = QWidget()
        layout = QHBoxLayout(page)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)

        self.frame_name_label = QLabel("Imagen")
        self.frame_name_label.setObjectName("muted")
        self.frame_name_label.setMinimumWidth(0)

        self.frame_duration_spin = QSpinBox()
        self.frame_duration_spin.setRange(20, 10000)
        self.frame_duration_spin.setSingleStep(10)
        self.frame_duration_spin.setSuffix(" ms")
        self.frame_duration_spin.setFixedWidth(92)
        self.frame_duration_spin.valueChanged.connect(self._duration_changed)

        layout.addWidget(self.frame_name_label, 1)
        layout.addWidget(self.frame_duration_spin)
        return page

    def _add_clip(self) -> None:
        clip = self.project.add_clip()
        self._refresh(ClipOutliner.TYPE_CLIP, clip.id)
        self.statusChanged.emit(f"●  Creado · {clip.name}")

    def _add_images(self) -> None:
        clip_id = self.outliner.selected_clip_id()
        if not clip_id:
            QMessageBox.information(
                self,
                "Selecciona un clip",
                "Crea o selecciona primero el clip donde quieres agregar imágenes.",
            )
            return

        paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Agregar imágenes al clip",
            "",
            "Imágenes PNG/WebP (*.png *.webp);;Todos los archivos (*)",
        )
        if paths:
            self._add_paths_to_clip(clip_id, paths)

    def _files_dropped(self, clip_id: str, paths: list[str]) -> None:
        self._add_paths_to_clip(clip_id, paths)

    def _add_paths_to_clip(self, clip_id: str, paths: list[str]) -> None:
        last_frame_id = ""
        failures: list[str] = []

        for path in paths:
            try:
                frame = self.project.add_frame(clip_id, path)
                last_frame_id = frame.id
            except CharacterProjectError as exc:
                failures.append(str(exc))

        if last_frame_id:
            self._refresh(ClipOutliner.TYPE_FRAME, last_frame_id)

        if failures:
            QMessageBox.warning(
                self,
                "Algunas imágenes no se agregaron",
                "\n".join(failures),
            )

    def _delete_selected(self) -> None:
        item_type, item_id = self.outliner.selected_identity()
        if not item_id:
            return

        if item_type == ClipOutliner.TYPE_CLIP:
            self.project.remove_clip(item_id)
        elif item_type == ClipOutliner.TYPE_FRAME:
            self.project.remove_frame(item_id)

        self.previewCleared.emit()
        self._refresh()

    def _selection_changed(self, item_type: str, item_id: str) -> None:
        self.add_images_button.setEnabled(bool(self.outliner.selected_clip_id()))
        self.delete_button.setEnabled(bool(item_id))

        if item_type == ClipOutliner.TYPE_CLIP:
            self.properties_stack.setVisible(True)
            clip = self.project.clip(item_id)

            self.clip_name_edit.blockSignals(True)
            self.clip_mode_combo.blockSignals(True)
            self.clip_name_edit.setText(clip.name)
            self.clip_mode_combo.setCurrentIndex(
                self.MODE_VALUES.index(clip.mode)
                if clip.mode in self.MODE_VALUES
                else 0
            )
            self.clip_name_edit.blockSignals(False)
            self.clip_mode_combo.blockSignals(False)
            self.properties_stack.setCurrentIndex(1)

            if clip.frames:
                self.previewRequested.emit(
                    clip.frames[0].path,
                    f"{clip.name} · {self._mode_label(clip.mode)}",
                )
            else:
                self.previewCleared.emit()
            return

        if item_type == ClipOutliner.TYPE_FRAME:
            self.properties_stack.setVisible(True)
            clip, frame = self.project.frame(item_id)

            self.frame_duration_spin.blockSignals(True)
            self.frame_duration_spin.setValue(frame.duration_ms)
            self.frame_duration_spin.blockSignals(False)
            self.frame_name_label.setText(Path(frame.path).name)
            self.properties_stack.setCurrentIndex(2)

            self.previewRequested.emit(
                frame.path,
                f"{clip.name} · {frame.duration_ms} ms",
            )
            return

        self.properties_stack.setCurrentIndex(0)
        self.properties_stack.setVisible(False)

    def _rename_selected_clip(self) -> None:
        item_type, item_id = self.outliner.selected_identity()
        if item_type != ClipOutliner.TYPE_CLIP or not item_id:
            return

        try:
            self.project.rename_clip(item_id, self.clip_name_edit.text())
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Nombre no válido", str(exc))
            return

        self._refresh(ClipOutliner.TYPE_CLIP, item_id)

    def _clip_mode_changed(self, index: int) -> None:
        item_type, item_id = self.outliner.selected_identity()
        if item_type != ClipOutliner.TYPE_CLIP or not item_id:
            return

        mode = self.MODE_VALUES[index]
        self.project.set_clip_mode(item_id, mode)
        self._refresh(ClipOutliner.TYPE_CLIP, item_id)

    def _duration_changed(self, value: int) -> None:
        item_type, item_id = self.outliner.selected_identity()
        if item_type != ClipOutliner.TYPE_FRAME or not item_id:
            return

        self.project.set_frame_duration(item_id, value)
        self._refresh(ClipOutliner.TYPE_FRAME, item_id)

    def _frame_move_requested(
        self,
        frame_id: str,
        target_clip_id: str,
        target_index: int,
    ) -> None:
        self.project.move_frame(frame_id, target_clip_id, target_index)
        self._refresh(ClipOutliner.TYPE_FRAME, frame_id)

    def _save_project(self) -> None:
        if not self.project.has_content():
            return

        suggested = self.current_project_path or str(
            Path.cwd() / "lanfytuber_character.json"
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar proyecto de personaje",
            suggested,
            "Proyecto Lanfytuber (*.json)",
        )
        if not path:
            return

        try:
            saved = self.project.save(path)
        except (CharacterProjectError, OSError) as exc:
            QMessageBox.critical(self, "No se pudo guardar", str(exc))
            return

        self.current_project_path = str(saved)
        self.statusChanged.emit(f"●  Guardado · {saved.name}")

    def _load_project(self) -> None:
        start_dir = (
            str(Path(self.current_project_path).parent)
            if self.current_project_path
            else str(Path.cwd())
        )
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Cargar proyecto de personaje",
            start_dir,
            "Proyecto Lanfytuber (*.json)",
        )
        if not path:
            return

        try:
            project = CharacterProject.load(path)
        except CharacterProjectError as exc:
            QMessageBox.critical(self, "Proyecto no válido", str(exc))
            return

        self.project = project
        self.current_project_path = str(Path(path).resolve())
        self._refresh()

        missing = self.project.missing_files()
        if missing:
            QMessageBox.warning(
                self,
                "Faltan imágenes",
                "El proyecto cargó, pero no se encontraron estas imágenes:\n\n"
                + "\n".join(missing),
            )

        self.statusChanged.emit(f"●  Cargado · {Path(path).name}")

    def _refresh(self, selected_type: str = "", selected_id: str = "") -> None:
        self.outliner.rebuild(
            self.project,
            selected_type=selected_type,
            selected_id=selected_id,
        )
        self.save_project_button.setEnabled(self.project.has_content())
        self.add_images_button.setEnabled(bool(self.outliner.selected_clip_id()))

        if not selected_id:
            self.properties_stack.setCurrentIndex(0)
            self.properties_stack.setVisible(False)
            self.delete_button.setEnabled(False)

    @staticmethod
    def _mode_label(mode: str) -> str:
        if mode == "idle":
            return "Idle"
        if mode == "talk":
            return "Talk"
        return "Sin modo"

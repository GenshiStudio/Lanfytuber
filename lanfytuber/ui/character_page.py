from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.character_project import CharacterProject, CharacterProjectError
from ..runtime.clip_player import ClipPlayer
from .widgets.clip_outliner import ClipOutliner


class CharacterPage(QWidget):
    """Clip-based character editor and preview playback controller."""

    previewRequested = Signal(str, str)
    previewCleared = Signal()
    statusChanged = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.project = CharacterProject()
        self.current_project_path = ""

        self.clip_player = ClipPlayer(self)
        self.clip_player.frameChanged.connect(self._player_frame_changed)

        self._build_ui()
        self._refresh()

    def _build_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(2)

        self.add_clip_button = QToolButton()
        self.add_clip_button.setText("+ Clip")
        self.add_clip_button.setToolTip("Crear clip")

        self.add_images_button = QToolButton()
        self.add_images_button.setText("+ Img")
        self.add_images_button.setToolTip(
            "Agregar imágenes al clip seleccionado"
        )

        self.load_project_button = QToolButton()
        self.load_project_button.setText("Abrir")
        self.load_project_button.setToolTip("Cargar proyecto")

        self.save_project_button = QToolButton()
        self.save_project_button.setText("Guardar")
        self.save_project_button.setToolTip("Guardar proyecto")

        for button in (
            self.add_clip_button,
            self.add_images_button,
            self.load_project_button,
            self.save_project_button,
        ):
            button.setProperty("outlinerTool", True)
            button.setAutoRaise(True)

        self.add_clip_button.clicked.connect(self._add_clip)
        self.add_images_button.clicked.connect(self._add_images)
        self.load_project_button.clicked.connect(self._load_project)
        self.save_project_button.clicked.connect(self._save_project)

        toolbar.addWidget(self.add_clip_button)
        toolbar.addWidget(self.add_images_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.load_project_button)
        toolbar.addWidget(self.save_project_button)
        layout.addLayout(toolbar)

        self.outliner = ClipOutliner()
        self.outliner.identitySelectionChanged.connect(
            self._selection_changed
        )
        self.outliner.filesDropped.connect(self._files_dropped)
        self.outliner.frameMoveRequested.connect(
            self._frame_move_requested
        )
        self.outliner.frameDurationEdited.connect(
            self._duration_changed
        )
        self.outliner.clipRenameRequested.connect(
            self._rename_clip
        )
        self.outliner.clipModeRequested.connect(
            self._clip_mode_changed
        )
        self.outliner.deleteRequested.connect(
            self._delete_selected
        )

        layout.addWidget(self.outliner, 1)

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

        self.clip_player.stop(emit_signal=False)

        if item_type == ClipOutliner.TYPE_CLIP:
            self.project.remove_clip(item_id)
        elif item_type == ClipOutliner.TYPE_FRAME:
            self.project.remove_frame(item_id)
        else:
            return

        self.previewCleared.emit()
        self._refresh()

    def _selection_changed(self, item_type: str, item_id: str) -> None:
        self.add_images_button.setEnabled(
            bool(self.outliner.selected_clip_id())
        )

        if item_type == ClipOutliner.TYPE_CLIP:
            clip = self.project.clip(item_id)

            if clip.frames:
                self.clip_player.play(clip)
                self.statusChanged.emit(
                    f"●  Reproduciendo · {clip.name}"
                )
            else:
                self.clip_player.stop(emit_signal=False)
                self.previewCleared.emit()
            return

        if item_type == ClipOutliner.TYPE_FRAME:
            self.clip_player.stop(emit_signal=False)

            clip, frame = self.project.frame(item_id)
            self.previewRequested.emit(
                frame.path,
                f"{clip.name} · {frame.duration_ms} ms",
            )
            self.statusChanged.emit("●  Preview pausado")
            return

        self.clip_player.stop(emit_signal=False)
        self.previewCleared.emit()

    def _player_frame_changed(
        self,
        path: str,
        clip_name: str,
        frame_index: int,
        frame_count: int,
        duration_ms: int,
    ) -> None:
        self.previewRequested.emit(
            path,
            (
                f"{clip_name} · "
                f"{frame_index + 1}/{frame_count} · "
                f"{duration_ms} ms"
            ),
        )

    def _rename_clip(self, clip_id: str, name: str) -> None:
        try:
            self.project.rename_clip(clip_id, name)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Nombre no válido", str(exc))
        self._refresh(ClipOutliner.TYPE_CLIP, clip_id)

    def _clip_mode_changed(self, clip_id: str, mode: str) -> None:
        try:
            self.project.set_clip_mode(clip_id, mode)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Modo no válido", str(exc))
            return

        self._refresh(ClipOutliner.TYPE_CLIP, clip_id)

    def _duration_changed(self, frame_id: str, value: int) -> None:
        try:
            self.project.set_frame_duration(frame_id, value)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Duración no válida", str(exc))

        self._refresh(ClipOutliner.TYPE_FRAME, frame_id)

    def _frame_move_requested(
        self,
        frame_id: str,
        target_clip_id: str,
        target_index: int,
    ) -> None:
        final_index = self.project.move_frame(
            frame_id,
            target_clip_id,
            target_index,
        )
        self.outliner.apply_frame_move(
            frame_id,
            target_clip_id,
            final_index,
        )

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
            QMessageBox.critical(
                self,
                "No se pudo guardar",
                str(exc),
            )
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
            QMessageBox.critical(
                self,
                "Proyecto no válido",
                str(exc),
            )
            return

        self.clip_player.stop(emit_signal=False)
        self.project = project
        self.current_project_path = str(Path(path).resolve())
        self.previewCleared.emit()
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

    def _refresh(
        self,
        selected_type: str = "",
        selected_id: str = "",
    ) -> None:
        self.outliner.rebuild(
            self.project,
            selected_type=selected_type,
            selected_id=selected_id,
        )
        self.save_project_button.setEnabled(
            self.project.has_content()
        )
        self.add_images_button.setEnabled(
            bool(self.outliner.selected_clip_id())
        )

from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtCore import QSettings, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMenu,
    QMessageBox,
    QStyle,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from ..core.character_project import CharacterProject, CharacterProjectError, Clip
from ..runtime.clip_player import ClipPlayer
from ..runtime.mode_controller import ModeController
from .widgets.clip_outliner import ClipOutliner


class CharacterPage(QWidget):
    """Clip-based character editor and preview playback controller."""

    previewRequested = Signal(str, str)
    previewCleared = Signal()
    statusChanged = Signal(str)
    manualOverrideRequested = Signal()
    projectLoaded = Signal()
    movementTriggered = Signal(str)

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.project = CharacterProject()
        self.current_project_path = ""
        self._settings = QSettings()

        self._movement_last_mode = ""
        self._movement_last_clip_id = ""
        self._movement_last_frame_path = ""

        self.clip_player = ClipPlayer(self)
        self.clip_player.frameChanged.connect(self._player_frame_changed)
        self.clip_player.clipStarted.connect(self._clip_started)
        self.clip_player.clipFinished.connect(self._mode_clip_finished)

        self.mode_controller = ModeController(self)
        self.mode_controller.clipRequested.connect(self._play_mode_clip)
        self.mode_controller.modeChanged.connect(self._mode_started)
        self.mode_controller.stopped.connect(self._mode_stopped)

        self._build_ui()
        self._refresh()
        self._sync_mode_buttons()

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

        self.idle_mode_button = QToolButton()
        self.idle_mode_button.setText("●")
        self.idle_mode_button.setToolTip("Idle — iniciar / pausar")
        self.idle_mode_button.setProperty("modeControl", "idle")
        self.idle_mode_button.clicked.connect(
            lambda: self._toggle_mode("idle")
        )

        self.talk_mode_button = QToolButton()
        self.talk_mode_button.setText("●")
        self.talk_mode_button.setToolTip("Talk — iniciar / pausar")
        self.talk_mode_button.setProperty("modeControl", "talk")
        self.talk_mode_button.clicked.connect(
            lambda: self._toggle_mode("talk")
        )

        self.mode_menu_button = QToolButton()
        self.mode_menu_button.setText("▾")
        self.mode_menu_button.setToolTip("Orden: Secuencial")
        self.mode_menu_button.setProperty("modeMenu", True)
        self.mode_menu_button.setPopupMode(
            QToolButton.ToolButtonPopupMode.InstantPopup
        )

        mode_menu = QMenu(self.mode_menu_button)
        self.sequential_action = mode_menu.addAction("Secuencial")
        self.sequential_action.setCheckable(True)
        self.random_action = mode_menu.addAction("Random")
        self.random_action.setCheckable(True)
        self.sequential_action.triggered.connect(
            lambda: self._set_selection_mode("sequential")
        )
        self.random_action.triggered.connect(
            lambda: self._set_selection_mode("random")
        )
        self.mode_menu_button.setMenu(mode_menu)

        self.load_project_button = QToolButton()
        self.load_project_button.setIcon(
            self.style().standardIcon(
                QStyle.StandardPixmap.SP_DialogOpenButton
            )
        )
        self.load_project_button.setIconSize(QSize(16, 16))
        self.load_project_button.setToolTip("Abrir workflow")

        self.save_as_project_button = QToolButton()
        self.save_as_project_button.setIcon(
            self._make_save_as_icon()
        )
        self.save_as_project_button.setIconSize(QSize(16, 16))
        self.save_as_project_button.setToolTip("Guardar como…")

        self.save_project_button = QToolButton()
        self.save_project_button.setIcon(
            self.style().standardIcon(
                QStyle.StandardPixmap.SP_DialogSaveButton
            )
        )
        self.save_project_button.setIconSize(QSize(16, 16))
        self.save_project_button.setToolTip("Guardar")

        for button in (
            self.add_clip_button,
            self.add_images_button,
            self.load_project_button,
            self.save_as_project_button,
            self.save_project_button,
        ):
            button.setProperty("outlinerTool", True)
            button.setAutoRaise(True)

        for button in (
            self.idle_mode_button,
            self.talk_mode_button,
            self.mode_menu_button,
        ):
            button.setAutoRaise(True)

        self.add_clip_button.clicked.connect(self._add_clip)
        self.add_images_button.clicked.connect(self._add_images)
        self.load_project_button.clicked.connect(self._load_project)
        self.save_as_project_button.clicked.connect(
            self._save_project_as
        )
        self.save_project_button.clicked.connect(self._save_project)

        toolbar.addWidget(self.add_clip_button)
        toolbar.addWidget(self.add_images_button)
        toolbar.addSpacing(4)
        toolbar.addWidget(self.idle_mode_button)
        toolbar.addWidget(self.talk_mode_button)
        toolbar.addWidget(self.mode_menu_button)
        toolbar.addStretch(1)
        toolbar.addWidget(self.load_project_button)
        toolbar.addWidget(self.save_as_project_button)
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
        self.outliner.clipMoveRequested.connect(
            self._clip_move_requested
        )
        self.outliner.expansionChanged.connect(
            self._persist_expanded_state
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
        self.outliner.clipCyclesEdited.connect(
            self._clip_cycles_changed
        )
        self.outliner.duplicateClipRequested.connect(
            self._duplicate_clip
        )
        self.outliner.deleteRequested.connect(
            self._delete_selected
        )

        layout.addWidget(self.outliner, 1)

    def _make_save_as_icon(self) -> QIcon:
        base = self.style().standardIcon(
            QStyle.StandardPixmap.SP_DialogSaveButton
        )
        pixmap = QPixmap(18, 18)
        pixmap.fill(Qt.GlobalColor.transparent)

        painter = QPainter(pixmap)
        painter.drawPixmap(0, 1, base.pixmap(16, 16))
        painter.setPen(QPen(QColor("#f0f2f5"), 2))
        painter.drawLine(12, 11, 12, 17)
        painter.drawLine(9, 14, 15, 14)
        painter.end()

        return QIcon(pixmap)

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

    def _duplicate_clip(self, clip_id: str) -> None:
        self._stop_mode_playback()
        self.clip_player.stop(emit_signal=False)

        duplicate = self.project.duplicate_clip(clip_id)
        self._refresh(ClipOutliner.TYPE_CLIP, duplicate.id)
        self.statusChanged.emit(
            f"●  Duplicado · {duplicate.name}"
        )

    def _delete_selected(self) -> None:
        item_type, item_id = self.outliner.selected_identity()
        if not item_id:
            return

        self._stop_mode_playback()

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
            self._stop_mode_playback()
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
            self._stop_mode_playback()
            self.clip_player.stop(emit_signal=False)

            clip, frame = self.project.frame(item_id)
            self._note_frame_transition(frame.path)
            self.previewRequested.emit(
                frame.path,
                f"{clip.name} · {frame.duration_ms} ms",
            )
            self.statusChanged.emit("●  Preview pausado")
            return

        self.clip_player.stop(emit_signal=False)
        self.previewCleared.emit()

    def _toggle_mode(self, mode: str) -> None:
        self.manualOverrideRequested.emit()
        self.clip_player.stop(emit_signal=False)

        started = self.mode_controller.toggle(
            mode,
            self.project,
            self.project.clip_selection,
        )
        self._sync_mode_buttons()

        if not started:
            if not self.project.clips_for_mode(mode):
                self.statusChanged.emit(
                    f"●  Sin clips {self._mode_label(mode)}"
                )
            else:
                self.statusChanged.emit("●  Preview pausado")

    def apply_audio_mode(self, mode: str) -> None:
        """Switch Idle/Talk from the audio gate without toggling a mode off."""
        if mode not in ("idle", "talk"):
            return

        if self.mode_controller.active_mode == mode:
            return

        self.clip_player.stop(emit_signal=False)

        started = self.mode_controller.activate(
            mode,
            self.project,
            self.project.clip_selection,
        )
        self._sync_mode_buttons()

        if not started:
            self.statusChanged.emit(
                f"●  Sin clips {self._mode_label(mode)}"
            )

    def _set_selection_mode(self, selection: str) -> None:
        try:
            self.project.set_clip_selection(selection)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Modo no válido", str(exc))
            return

        self.mode_controller.set_strategy(selection)
        self._sync_selection_menu()

    def _play_mode_clip(self, clip: Clip, cycles: int) -> None:
        self.clip_player.play(clip, loop_limit=cycles)
        self.statusChanged.emit(
            f"●  {self._mode_label(clip.mode)} · "
            f"{clip.name} · {cycles}×"
        )

    def _clip_started(
        self,
        clip_id: str,
        clip_name: str,
    ) -> None:
        previous = self._movement_last_clip_id
        if previous and previous != clip_id:
            self.movementTriggered.emit("clip")
        self._movement_last_clip_id = clip_id

    def _mode_clip_finished(self, clip_id: str) -> None:
        if self.mode_controller.active_mode:
            self.mode_controller.advance()

    def _mode_started(self, mode: str) -> None:
        previous = self._movement_last_mode
        if previous and previous != mode:
            self.movementTriggered.emit("mode")
        self._movement_last_mode = mode
        self._sync_mode_buttons()

    def _mode_stopped(self) -> None:
        self.clip_player.stop(emit_signal=False)
        self._movement_last_mode = ""
        self._sync_mode_buttons()

    def _stop_mode_playback(self) -> None:
        if self.mode_controller.active_mode:
            self.mode_controller.stop()
        self._sync_mode_buttons()

    def _sync_mode_buttons(self) -> None:
        active = self.mode_controller.active_mode

        for button, mode in (
            (self.idle_mode_button, "idle"),
            (self.talk_mode_button, "talk"),
        ):
            button.setProperty("active", active == mode)
            button.style().unpolish(button)
            button.style().polish(button)
            button.update()

        self._sync_selection_menu()

    def _sync_selection_menu(self) -> None:
        sequential = self.project.clip_selection == "sequential"
        self.sequential_action.setChecked(sequential)
        self.random_action.setChecked(not sequential)
        self.mode_menu_button.setToolTip(
            "Orden: Secuencial" if sequential else "Orden: Random"
        )

    def _player_frame_changed(
        self,
        path: str,
        clip_name: str,
        frame_index: int,
        frame_count: int,
        duration_ms: int,
    ) -> None:
        self._note_frame_transition(path)
        self.previewRequested.emit(
            path,
            (
                f"{clip_name} · "
                f"{frame_index + 1}/{frame_count} · "
                f"{duration_ms} ms"
            ),
        )

    def _note_frame_transition(self, path: str) -> None:
        previous = self._movement_last_frame_path
        if previous and previous != path:
            self.movementTriggered.emit("frame")
        self._movement_last_frame_path = path

    def _reset_movement_tracking(self) -> None:
        self._movement_last_mode = ""
        self._movement_last_clip_id = ""
        self._movement_last_frame_path = ""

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

    def _clip_cycles_changed(self, clip_id: str, cycles: int) -> None:
        try:
            self.project.set_clip_cycles(clip_id, cycles)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Ciclos no válidos", str(exc))

        self._refresh(ClipOutliner.TYPE_CLIP, clip_id)

    def _duration_changed(self, frame_id: str, value: int) -> None:
        try:
            self.project.set_frame_duration(frame_id, value)
        except CharacterProjectError as exc:
            QMessageBox.warning(self, "Duración no válida", str(exc))

        self._refresh(ClipOutliner.TYPE_FRAME, frame_id)

    def _clip_move_requested(
        self,
        clip_id: str,
        target_index: int,
    ) -> None:
        final_index = self.project.move_clip(
            clip_id,
            target_index,
        )
        self.outliner.apply_clip_move(
            clip_id,
            final_index,
        )
        self.statusChanged.emit("●  Orden de clips actualizado")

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

        if not self.current_project_path:
            self._save_project_as()
            return

        target = self._resolve_current_workflow_path()
        if target is None:
            self._save_project_as()
            return

        self._write_project(target)

    def _save_project_as(self) -> None:
        if not self.project.has_content():
            return

        suggested = self.current_project_path or str(
            Path.cwd() / "lanfytuber_character.json"
        )
        path, _ = QFileDialog.getSaveFileName(
            self,
            "Guardar workflow como",
            suggested,
            "Proyecto Lanfytuber (*.json)",
        )
        if not path:
            return

        self._write_project(Path(path))

    def _write_project(self, target: Path) -> bool:
        try:
            saved = self.project.save(target)
        except (CharacterProjectError, OSError) as exc:
            QMessageBox.critical(
                self,
                "No se pudo guardar",
                str(exc),
            )
            return False

        self.current_project_path = str(saved)
        self._remember_workflow(saved)
        self._persist_expanded_state()
        self.statusChanged.emit(f"●  Guardado · {saved.name}")
        return True

    def _resolve_current_workflow_path(self) -> Path | None:
        if not self.current_project_path:
            return None

        current = Path(self.current_project_path)
        if current.is_file():
            return current

        fingerprint = str(
            self._settings.value(
                "workflow/last_fingerprint",
                "",
            )
            or ""
        )
        renamed = self._find_renamed_workflow(
            current.parent,
            fingerprint,
        )

        if renamed is not None:
            self.current_project_path = str(renamed)
            return renamed

        return None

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

        self._open_project_path(Path(path), silent=False)

    def restore_last_workflow(self) -> None:
        """Restore the last workflow, including a Windows filename rename."""
        raw_path = str(
            self._settings.value("workflow/last_path", "") or ""
        )
        fingerprint = str(
            self._settings.value("workflow/last_fingerprint", "") or ""
        )

        if not raw_path:
            return

        remembered = Path(raw_path)

        if remembered.is_file():
            if self._open_project_path(remembered, silent=True):
                return

            # Existing but unreadable/corrupt: fail cleanly.
            self._forget_workflow()
            return

        renamed = self._find_renamed_workflow(
            remembered.parent,
            fingerprint,
        )
        if renamed is not None:
            if self._open_project_path(renamed, silent=True):
                self.statusChanged.emit(
                    f"●  Restaurado · {renamed.name}"
                )
                return

        self._forget_workflow()

    def _open_project_path(
        self,
        path: Path,
        *,
        silent: bool,
    ) -> bool:
        try:
            project = CharacterProject.load(path)
        except CharacterProjectError as exc:
            if not silent:
                QMessageBox.critical(
                    self,
                    "Proyecto no válido",
                    str(exc),
                )
            return False

        resolved = Path(path).expanduser().resolve()
        fingerprint = CharacterProject.file_fingerprint(resolved)
        expanded_state = self._expansion_state_for_workflow(
            resolved,
            fingerprint,
        )

        self._stop_mode_playback()
        self.clip_player.stop(emit_signal=False)
        self._reset_movement_tracking()
        self.project = project
        self.current_project_path = str(resolved)
        self.previewCleared.emit()
        self._refresh(expanded_state=expanded_state)
        self._sync_mode_buttons()
        self._remember_workflow(resolved)
        self.projectLoaded.emit()

        missing = self.project.missing_files()
        if missing and not silent:
            QMessageBox.warning(
                self,
                "Faltan imágenes",
                "El proyecto cargó, pero no se encontraron estas imágenes:\n\n"
                + "\n".join(missing),
            )

        self.statusChanged.emit(f"●  Cargado · {resolved.name}")
        return True

    def _remember_workflow(self, path: Path) -> None:
        resolved = Path(path).expanduser().resolve()
        fingerprint = CharacterProject.file_fingerprint(resolved)

        if not fingerprint:
            return

        self._settings.setValue(
            "workflow/last_path",
            str(resolved),
        )
        self._settings.setValue(
            "workflow/last_fingerprint",
            fingerprint,
        )
        self._settings.sync()
        self._persist_expanded_state()

    def _forget_workflow(self) -> None:
        self._settings.remove("workflow/last_path")
        self._settings.remove("workflow/last_fingerprint")
        self._settings.remove("workflow/last_expansion")
        self._settings.sync()

    def _persist_expanded_state(self) -> None:
        if not self.current_project_path:
            return

        state = self.outliner.expanded_state()
        self._settings.setValue(
            "workflow/last_expansion",
            json.dumps(state, separators=(",", ":")),
        )
        self._settings.sync()

    def _expansion_state_for_workflow(
        self,
        path: Path,
        fingerprint: str,
    ) -> dict[str, bool]:
        remembered_path = str(
            self._settings.value("workflow/last_path", "") or ""
        )
        remembered_fingerprint = str(
            self._settings.value(
                "workflow/last_fingerprint",
                "",
            )
            or ""
        )

        same_path = (
            remembered_path
            and Path(remembered_path) == path
        )
        same_identity = (
            fingerprint
            and fingerprint == remembered_fingerprint
        )

        if not same_path and not same_identity:
            return {}

        raw = str(
            self._settings.value(
                "workflow/last_expansion",
                "",
            )
            or ""
        )
        if not raw:
            return {}

        try:
            payload = json.loads(raw)
        except (TypeError, json.JSONDecodeError):
            return {}

        if not isinstance(payload, dict):
            return {}

        return {
            str(key): bool(value)
            for key, value in payload.items()
        }

    def _find_renamed_workflow(
        self,
        directory: Path,
        fingerprint: str,
    ) -> Path | None:
        if not fingerprint or not directory.is_dir():
            return None

        try:
            candidates = sorted(
                directory.glob("*.json"),
                key=lambda path: path.name.casefold(),
            )
        except OSError:
            return None

        for candidate in candidates:
            if CharacterProject.file_fingerprint(candidate) == fingerprint:
                return candidate.resolve()

        return None

    def _refresh(
        self,
        selected_type: str = "",
        selected_id: str = "",
        expanded_state: dict[str, bool] | None = None,
    ) -> None:
        self.outliner.rebuild(
            self.project,
            selected_type=selected_type,
            selected_id=selected_id,
            expanded_state=expanded_state,
        )
        has_content = self.project.has_content()
        self.save_project_button.setEnabled(has_content)
        self.save_as_project_button.setEnabled(has_content)
        self.add_images_button.setEnabled(
            bool(self.outliner.selected_clip_id())
        )

    @staticmethod
    def _mode_label(mode: str) -> str:
        if mode == "idle":
            return "Idle"
        if mode == "talk":
            return "Talk"
        return "Sin modo"

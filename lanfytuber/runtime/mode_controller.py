from __future__ import annotations

import random

from PySide6.QtCore import QObject, Signal

from ..core.character_project import CharacterProject, Clip


class ModeController(QObject):
    """Selects clips for the active Idle/Talk pool."""

    clipRequested = Signal(object, int)
    modeChanged = Signal(str)
    stopped = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.active_mode = ""
        self.strategy = "sequential"
        self._project: CharacterProject | None = None
        self._last_clip_id = {"idle": "", "talk": ""}
        self._current_clip_id = ""

    def toggle(
        self,
        mode: str,
        project: CharacterProject,
        strategy: str,
    ) -> bool:
        if self.active_mode == mode:
            self.stop()
            return False

        return self.activate(mode, project, strategy)

    def activate(
        self,
        mode: str,
        project: CharacterProject,
        strategy: str,
    ) -> bool:
        """Activate a mode idempotently; used by automatic audio control."""
        if mode not in ("idle", "talk"):
            return False

        if (
            self.active_mode == mode
            and self._project is project
            and self._pool()
        ):
            return True

        self.active_mode = mode
        self._project = project
        self.strategy = strategy
        self._current_clip_id = ""

        if not self._pool():
            self.stop()
            return False

        self.modeChanged.emit(mode)
        self.advance()
        return True

    def stop(self) -> None:
        was_active = bool(self.active_mode)
        self.active_mode = ""
        self._project = None
        self._current_clip_id = ""

        if was_active:
            self.stopped.emit()

    def set_strategy(self, strategy: str) -> None:
        if strategy in ("sequential", "random"):
            self.strategy = strategy

    def advance(self) -> None:
        pool = self._pool()
        if not pool or not self.active_mode:
            self.stop()
            return

        clip = self._choose_clip(pool)
        self._current_clip_id = clip.id
        self.clipRequested.emit(clip, clip.cycles)

    def _pool(self) -> list[Clip]:
        if self._project is None or not self.active_mode:
            return []
        return self._project.clips_for_mode(self.active_mode)

    def _choose_clip(self, pool: list[Clip]) -> Clip:
        last_id = self._last_clip_id.get(self.active_mode, "")

        if self.strategy == "random":
            if len(pool) == 1:
                clip = pool[0]
            else:
                choices = [
                    clip for clip in pool
                    if clip.id != last_id
                ]
                clip = random.choice(choices or pool)

            self._last_clip_id[self.active_mode] = clip.id
            return clip

        # Sequential order always follows CharacterProject.clips, which is
        # the same root order shown by the outliner. Track by clip id rather
        # than by stale numeric index so drag-reordering applies immediately.
        index_by_id = {
            clip.id: index
            for index, clip in enumerate(pool)
        }

        if last_id in index_by_id:
            next_index = (index_by_id[last_id] + 1) % len(pool)
        else:
            next_index = 0

        clip = pool[next_index]
        self._last_clip_id[self.active_mode] = clip.id
        return clip

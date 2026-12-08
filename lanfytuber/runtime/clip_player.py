from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Qt, Signal

from ..core.character_project import Clip


class ClipPlayer(QObject):
    """Timer-driven clip player that only wakes up on frame changes."""

    frameChanged = Signal(str, str, int, int, int)
    clipStarted = Signal(str, str)
    clipFinished = Signal(str)
    playbackStopped = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._advance)

        self._clip_id = ""
        self._clip_name = ""
        self._frames: list[tuple[str, int]] = []
        self._index = -1
        self._loop_limit: int | None = None
        self._loops_completed = 0

    @property
    def clip_id(self) -> str:
        return self._clip_id

    @property
    def is_playing(self) -> bool:
        return bool(self._frames)

    def play(
        self,
        clip: Clip,
        *,
        loop_limit: int | None = None,
    ) -> None:
        """Start a clip from frame zero.

        loop_limit=None means infinite playback. A positive loop limit emits
        clipFinished after that many complete passes through the clip.
        """
        self.stop(emit_signal=False)

        if not clip.frames:
            self.playbackStopped.emit()
            return

        self._clip_id = clip.id
        self._clip_name = clip.name
        self._frames = [
            (frame.path, max(1, int(frame.duration_ms)))
            for frame in clip.frames
        ]
        self._index = 0
        self._loop_limit = (
            max(1, int(loop_limit))
            if loop_limit is not None
            else None
        )
        self._loops_completed = 0

        self.clipStarted.emit(
            self._clip_id,
            self._clip_name,
        )
        self._emit_current_frame()

    def stop(self, *, emit_signal: bool = True) -> None:
        was_active = bool(self._frames) or self._timer.isActive()

        self._timer.stop()
        self._clip_id = ""
        self._clip_name = ""
        self._frames = []
        self._index = -1
        self._loop_limit = None
        self._loops_completed = 0

        if emit_signal and was_active:
            self.playbackStopped.emit()

    def _advance(self) -> None:
        if not self._frames:
            return

        at_last_frame = self._index == len(self._frames) - 1
        if at_last_frame:
            self._loops_completed += 1

            if (
                self._loop_limit is not None
                and self._loops_completed >= self._loop_limit
            ):
                finished_clip_id = self._clip_id
                self.stop(emit_signal=False)
                self.clipFinished.emit(finished_clip_id)
                return

            self._index = 0
        else:
            self._index += 1

        self._emit_current_frame()

    def _emit_current_frame(self) -> None:
        if not self._frames or self._index < 0:
            return

        path, duration_ms = self._frames[self._index]
        total = len(self._frames)

        self.frameChanged.emit(
            path,
            self._clip_name,
            self._index,
            total,
            duration_ms,
        )

        # Infinite single-frame preview is already stable. Finite mode
        # playback still needs the timer so its cycle count can advance.
        if total > 1 or self._loop_limit is not None:
            self._timer.start(duration_ms)

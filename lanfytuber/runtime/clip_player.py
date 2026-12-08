from __future__ import annotations

from PySide6.QtCore import QObject, QTimer, Qt, Signal

from ..core.character_project import Clip


class ClipPlayer(QObject):
    """Timer-driven clip player that only wakes up on frame changes."""

    frameChanged = Signal(str, str, int, int, int)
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

    @property
    def clip_id(self) -> str:
        return self._clip_id

    @property
    def is_playing(self) -> bool:
        return bool(self._frames)

    def play(self, clip: Clip) -> None:
        """Start the selected clip from frame zero and loop it."""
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

        self._emit_current_frame()

    def stop(self, *, emit_signal: bool = True) -> None:
        was_active = bool(self._frames) or self._timer.isActive()

        self._timer.stop()
        self._clip_id = ""
        self._clip_name = ""
        self._frames = []
        self._index = -1

        if emit_signal and was_active:
            self.playbackStopped.emit()

    def _advance(self) -> None:
        if not self._frames:
            return

        self._index = (self._index + 1) % len(self._frames)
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

        # A one-frame clip is already a stable loop. Do not wake the timer
        # repeatedly just to redraw the same image.
        if total > 1:
            self._timer.start(duration_ms)

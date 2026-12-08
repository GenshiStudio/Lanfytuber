from __future__ import annotations

from dataclasses import dataclass
from math import sin, pi
from time import monotonic

from PySide6.QtCore import QObject, QTimer, Qt, Signal


@dataclass
class MovementProfile:
    enabled: bool = True
    intensity: int = 50
    bounce: int = 20
    squash: int = 15
    tilt: int = 2
    smoothing: int = 65
    anchor: str = "base"


@dataclass
class _Impulse:
    level: str
    started_at: float
    direction: int


class MovementEngine(QObject):
    """Composes transient movement impulses from mode/clip/frame changes."""

    transformChanged = Signal(float, float, float, float, str)

    LEVELS = ("mode", "clip", "frame")

    def __init__(self, parent=None) -> None:
        super().__init__(parent)

        self.master_enabled = True
        self.profiles = {
            "mode": MovementProfile(
                intensity=55,
                bounce=30,
                squash=25,
                tilt=3,
                smoothing=72,
            ),
            "clip": MovementProfile(
                intensity=38,
                bounce=18,
                squash=15,
                tilt=2,
                smoothing=64,
            ),
            "frame": MovementProfile(
                intensity=22,
                bounce=8,
                squash=7,
                tilt=1,
                smoothing=55,
            ),
        }

        self._impulses: dict[str, _Impulse] = {}
        self._direction = {
            "mode": -1,
            "clip": 1,
            "frame": -1,
        }

        self._timer = QTimer(self)
        self._timer.setInterval(33)
        self._timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._timer.timeout.connect(self._tick)

    def set_master_enabled(self, enabled: bool) -> None:
        self.master_enabled = bool(enabled)
        if not self.master_enabled:
            self.reset()

    def set_profile(
        self,
        level: str,
        profile: MovementProfile,
    ) -> None:
        if level not in self.LEVELS:
            return
        self.profiles[level] = profile

    def trigger(self, level: str) -> None:
        if not self.master_enabled or level not in self.LEVELS:
            return

        profile = self.profiles[level]
        if not profile.enabled or profile.intensity <= 0:
            return

        self._direction[level] *= -1
        self._impulses[level] = _Impulse(
            level=level,
            started_at=monotonic(),
            direction=self._direction[level],
        )

        if not self._timer.isActive():
            self._timer.start()

        self._tick()

    def reset(self) -> None:
        self._timer.stop()
        self._impulses.clear()
        self.transformChanged.emit(
            1.0,
            1.0,
            0.0,
            0.0,
            "base",
        )

    def _tick(self) -> None:
        if not self.master_enabled:
            self.reset()
            return

        now = monotonic()
        expired: list[str] = []

        scale_x = 1.0
        scale_y = 1.0
        rotation = 0.0
        offset_y = 0.0

        strongest_level = ""
        strongest_weight = -1.0

        for level, impulse in list(self._impulses.items()):
            profile = self.profiles[level]

            if not profile.enabled:
                expired.append(level)
                continue

            duration = self._duration_seconds(profile.smoothing)
            progress = (now - impulse.started_at) / duration

            if progress >= 1.0:
                expired.append(level)
                continue

            progress = max(0.0, progress)
            decay = (1.0 - progress) ** 1.6

            # Bounce has a small rebound. Squash uses one soft compression
            # pulse so it never flips into a cartoonish inverse deformation.
            bounce_wave = sin(progress * pi * 2.0) * decay
            squash_wave = max(0.0, sin(progress * pi)) * decay
            tilt_wave = sin(progress * pi * 1.45) * decay

            strength = max(0.0, min(profile.intensity, 100)) / 100.0

            bounce = (
                max(0.0, min(profile.bounce, 100))
                / 100.0
                * 0.038
                * strength
                * bounce_wave
            )
            squash = (
                max(0.0, min(profile.squash, 100))
                / 100.0
                * 0.055
                * strength
                * squash_wave
            )
            tilt = (
                max(0.0, min(profile.tilt, 10))
                * strength
                * tilt_wave
                * impulse.direction
            )

            offset_y -= bounce
            scale_x += squash * 0.62
            scale_y -= squash
            rotation += tilt

            weight = strength * decay
            if weight > strongest_weight:
                strongest_weight = weight
                strongest_level = level

        for level in expired:
            self._impulses.pop(level, None)

        if not self._impulses:
            self._timer.stop()
            self.transformChanged.emit(
                1.0,
                1.0,
                0.0,
                0.0,
                "base",
            )
            return

        scale_x = max(0.93, min(scale_x, 1.07))
        scale_y = max(0.92, min(scale_y, 1.06))
        rotation = max(-6.0, min(rotation, 6.0))
        offset_y = max(-0.06, min(offset_y, 0.04))

        anchor = "base"
        if strongest_level:
            candidate = self.profiles[strongest_level].anchor
            if candidate in ("base", "center"):
                anchor = candidate

        self.transformChanged.emit(
            scale_x,
            scale_y,
            rotation,
            offset_y,
            anchor,
        )

    @staticmethod
    def _duration_seconds(smoothing: int) -> float:
        value = max(0, min(int(smoothing), 100))
        return 0.16 + (value / 100.0) * 0.70

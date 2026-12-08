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
        self._preview_component = ""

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

        self._preview_component = ""

        self._direction[level] *= -1
        self._impulses[level] = _Impulse(
            level=level,
            started_at=monotonic(),
            direction=self._direction[level],
        )

        if not self._timer.isActive():
            self._timer.start()

        self._tick()

    def preview(
        self,
        level: str,
        component: str = "",
    ) -> None:
        """Show an immediately visible sample of one movement profile."""
        if not self.master_enabled or level not in self.LEVELS:
            return

        profile = self.profiles[level]
        if not profile.enabled or profile.intensity <= 0:
            self.reset()
            return

        self._preview_component = component

        duration = self._duration_seconds(profile.smoothing)

        # Start part-way through the impulse so slider edits are immediately
        # visible instead of repeatedly sampling the neutral t=0 frame.
        self._impulses = {
            level: _Impulse(
                level=level,
                started_at=monotonic() - (duration * 0.22),
                direction=1,
            )
        }

        if not self._timer.isActive():
            self._timer.start()

        self._tick()

    def reset(self) -> None:
        self._timer.stop()
        self._impulses.clear()
        self._preview_component = ""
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

            # Perceptual curves keep the lower half of each slider useful.
            # Zero is still truly zero, while small non-zero values no longer
            # disappear visually.
            strength = self._curve(profile.intensity, 100, 0.68)
            bounce_amount = self._curve(profile.bounce, 100, 0.78)
            squash_amount = self._curve(profile.squash, 100, 0.78)
            tilt_amount = self._curve(profile.tilt, 10, 0.82)

            if self._preview_component == "bounce":
                squash_amount = 0.0
                tilt_amount = 0.0
            elif self._preview_component == "squash":
                bounce_amount = 0.0
                tilt_amount = 0.0
            elif self._preview_component == "tilt":
                bounce_amount = 0.0
                squash_amount = 0.0

            bounce = (
                bounce_amount
                * 0.145
                * strength
                * bounce_wave
            )
            squash = (
                squash_amount
                * 0.165
                * strength
                * squash_wave
            )
            tilt = (
                tilt_amount
                * 11.0
                * strength
                * tilt_wave
                * impulse.direction
            )

            # Bounce respects the selected anchor. With Base it is
            # an elastic vertical deformation around the fixed lower edge,
            # so the PNG never lifts off its floor. Center keeps the older
            # whole-image translation behaviour.
            if profile.anchor == "base":
                scale_y += bounce
            else:
                offset_y -= bounce

            # Squash/stretch uses the bottom-center pivot when Base is
            # selected: the PNG widens in X and compresses toward its fixed
            # lower edge, matching a bottom-pivot transform in Blender.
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

        scale_x = max(0.88, min(scale_x, 1.16))
        scale_y = max(0.82, min(scale_y, 1.12))
        rotation = max(-12.0, min(rotation, 12.0))
        offset_y = max(-0.13, min(offset_y, 0.09))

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
    def _curve(value: int, maximum: int, exponent: float) -> float:
        clamped = max(0.0, min(float(value), float(maximum)))
        if clamped <= 0.0:
            return 0.0
        return (clamped / float(maximum)) ** exponent

    @staticmethod
    def _duration_seconds(smoothing: int) -> float:
        value = max(0, min(int(smoothing), 100))
        return 0.16 + (value / 100.0) * 0.70

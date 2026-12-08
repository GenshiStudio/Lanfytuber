from __future__ import annotations

import json
import os
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar


class CharacterProjectError(ValueError):
    """Raised when a character project cannot be read or validated."""


@dataclass
class Frame:
    id: str
    path: str
    duration_ms: int = 120


@dataclass
class Clip:
    id: str
    name: str
    mode: str = "none"
    frames: list[Frame] = field(default_factory=list)


@dataclass
class CharacterProject:
    """Qt-independent character model based on clips and frames."""

    FORMAT: ClassVar[str] = "lanfytuber-character"
    VERSION: ClassVar[int] = 2
    SUPPORTED_SUFFIXES: ClassVar[set[str]] = {".png", ".webp"}
    MODES: ClassVar[tuple[str, ...]] = ("none", "idle", "talk")

    clips: list[Clip] = field(default_factory=list)

    def add_clip(self, name: str | None = None) -> Clip:
        clip = Clip(
            id=self._new_id("clip"),
            name=name or self._next_clip_name(),
        )
        self.clips.append(clip)
        return clip

    def remove_clip(self, clip_id: str) -> None:
        self.clips = [clip for clip in self.clips if clip.id != clip_id]

    def rename_clip(self, clip_id: str, name: str) -> None:
        clip = self.clip(clip_id)
        cleaned = name.strip()
        if not cleaned:
            raise CharacterProjectError("El nombre del clip no puede estar vacío.")
        clip.name = cleaned

    def set_clip_mode(self, clip_id: str, mode: str) -> None:
        if mode not in self.MODES:
            raise CharacterProjectError(f"Modo desconocido: {mode!r}")
        self.clip(clip_id).mode = mode

    def add_frame(
        self,
        clip_id: str,
        path: str | Path,
        *,
        duration_ms: int = 120,
    ) -> Frame:
        image_path = self._validate_image(path)
        frame = Frame(
            id=self._new_id("frame"),
            path=str(image_path),
            duration_ms=self._validate_duration(duration_ms),
        )
        self.clip(clip_id).frames.append(frame)
        return frame

    def remove_frame(self, frame_id: str) -> None:
        for clip in self.clips:
            clip.frames = [frame for frame in clip.frames if frame.id != frame_id]

    def set_frame_duration(self, frame_id: str, duration_ms: int) -> None:
        _, frame = self.frame(frame_id)
        frame.duration_ms = self._validate_duration(duration_ms)

    def move_frame(
        self,
        frame_id: str,
        target_clip_id: str,
        target_index: int | None = None,
    ) -> int:
        source_clip, frame = self.frame(frame_id)
        target_clip = self.clip(target_clip_id)

        old_index = source_clip.frames.index(frame)
        source_clip.frames.pop(old_index)

        if target_index is None:
            target_index = len(target_clip.frames)
        elif source_clip.id == target_clip.id and old_index < target_index:
            target_index -= 1

        target_index = max(0, min(target_index, len(target_clip.frames)))
        target_clip.frames.insert(target_index, frame)
        return target_index

    def clip(self, clip_id: str) -> Clip:
        for clip in self.clips:
            if clip.id == clip_id:
                return clip
        raise CharacterProjectError(f"No existe el clip {clip_id!r}.")

    def frame(self, frame_id: str) -> tuple[Clip, Frame]:
        for clip in self.clips:
            for frame in clip.frames:
                if frame.id == frame_id:
                    return clip, frame
        raise CharacterProjectError(f"No existe el frame {frame_id!r}.")

    def has_content(self) -> bool:
        return bool(self.clips)

    def missing_files(self) -> list[str]:
        missing: list[str] = []
        for clip in self.clips:
            for frame in clip.frames:
                if not Path(frame.path).is_file():
                    missing.append(frame.path)
        return missing

    def save(self, project_path: str | Path) -> Path:
        target = Path(project_path).expanduser()
        if target.suffix.lower() != ".json":
            target = target.with_suffix(".json")

        target = target.resolve()
        target.parent.mkdir(parents=True, exist_ok=True)

        payload = {
            "format": self.FORMAT,
            "version": self.VERSION,
            "clips": [
                {
                    "id": clip.id,
                    "name": clip.name,
                    "mode": clip.mode,
                    "frames": [
                        {
                            "id": frame.id,
                            "path": self._portable_path(frame.path, target.parent),
                            "duration_ms": frame.duration_ms,
                        }
                        for frame in clip.frames
                    ],
                }
                for clip in self.clips
            ],
        }

        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return target

    @classmethod
    def load(cls, project_path: str | Path) -> "CharacterProject":
        source = Path(project_path).expanduser().resolve()

        try:
            payload = json.loads(source.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise CharacterProjectError(
                f"No se pudo leer el proyecto: {exc}"
            ) from exc

        if not isinstance(payload, dict) or payload.get("format") != cls.FORMAT:
            raise CharacterProjectError(
                "El archivo no parece ser un proyecto de Lanfytuber."
            )

        version = payload.get("version")
        if version == 1:
            return cls._load_legacy_v1(payload, source.parent)
        if version != cls.VERSION:
            raise CharacterProjectError(
                f"Versión de proyecto no compatible: {version!r}"
            )

        raw_clips = payload.get("clips")
        if not isinstance(raw_clips, list):
            raise CharacterProjectError(
                "El proyecto no contiene una lista de clips válida."
            )

        project = cls()
        for raw_clip in raw_clips:
            if not isinstance(raw_clip, dict):
                raise CharacterProjectError("Hay un clip inválido en el proyecto.")

            mode = str(raw_clip.get("mode", "none"))
            if mode not in cls.MODES:
                mode = "none"

            clip = Clip(
                id=str(raw_clip.get("id") or cls._new_id("clip")),
                name=str(raw_clip.get("name") or "Clip"),
                mode=mode,
            )

            raw_frames = raw_clip.get("frames", [])
            if not isinstance(raw_frames, list):
                raise CharacterProjectError(
                    f"El clip {clip.name!r} no contiene frames válidos."
                )

            for raw_frame in raw_frames:
                if not isinstance(raw_frame, dict):
                    continue
                raw_path = raw_frame.get("path", "")
                if not isinstance(raw_path, str) or not raw_path:
                    continue

                path = Path(raw_path)
                if not path.is_absolute():
                    path = (source.parent / path).resolve()

                duration = raw_frame.get("duration_ms", 120)
                try:
                    duration = cls._validate_duration(int(duration))
                except (TypeError, ValueError, CharacterProjectError):
                    duration = 120

                clip.frames.append(
                    Frame(
                        id=str(raw_frame.get("id") or cls._new_id("frame")),
                        path=str(path),
                        duration_ms=duration,
                    )
                )

            project.clips.append(clip)

        return project

    @classmethod
    def _load_legacy_v1(
        cls,
        payload: dict,
        base_dir: Path,
    ) -> "CharacterProject":
        """Convert the old four-slot format into one-frame clips."""
        raw_images = payload.get("images")
        if not isinstance(raw_images, dict):
            raise CharacterProjectError("Proyecto V1 inválido.")

        project = cls()
        mapping = (
            ("idle", "Idle", "idle"),
            ("talking", "Talk", "talk"),
            ("blink", "Legacy Blink", "none"),
            ("talking_blink", "Legacy Talking + Blink", "none"),
        )

        for key, name, mode in mapping:
            raw = raw_images.get(key, "")
            if not isinstance(raw, str) or not raw:
                continue

            path = Path(raw)
            if not path.is_absolute():
                path = (base_dir / path).resolve()

            clip = project.add_clip(name)
            clip.mode = mode
            clip.frames.append(
                Frame(
                    id=cls._new_id("frame"),
                    path=str(path),
                    duration_ms=120,
                )
            )

        return project

    def _next_clip_name(self) -> str:
        used = {clip.name for clip in self.clips}
        index = 1
        while True:
            candidate = f"Clip {index:02d}"
            if candidate not in used:
                return candidate
            index += 1

    @classmethod
    def _validate_image(cls, path: str | Path) -> Path:
        image_path = Path(path).expanduser().resolve()
        if not image_path.is_file():
            raise CharacterProjectError(f"No existe la imagen: {image_path}")
        if image_path.suffix.lower() not in cls.SUPPORTED_SUFFIXES:
            raise CharacterProjectError("Formato no compatible. Usa PNG o WebP.")
        return image_path

    @staticmethod
    def _validate_duration(duration_ms: int) -> int:
        value = int(duration_ms)
        if not 20 <= value <= 10000:
            raise CharacterProjectError(
                "La duración debe estar entre 20 y 10000 ms."
            )
        return value

    @staticmethod
    def _portable_path(raw: str, project_dir: Path) -> str:
        absolute = Path(raw).expanduser().resolve()
        try:
            relative = os.path.relpath(absolute, project_dir)
        except ValueError:
            return str(absolute)
        return Path(relative).as_posix()

    @staticmethod
    def _new_id(prefix: str) -> str:
        return f"{prefix}_{uuid.uuid4().hex[:12]}"

from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import ClassVar


class CharacterProjectError(ValueError):
    """Raised when a character project cannot be read or validated."""


@dataclass
class CharacterProject:
    """Small, Qt-independent model for a PNGTuber character project."""

    FORMAT: ClassVar[str] = "lanfytuber-character"
    VERSION: ClassVar[int] = 1
    STATES: ClassVar[tuple[str, ...]] = (
        "idle",
        "talking",
        "blink",
        "talking_blink",
    )
    REQUIRED_STATES: ClassVar[tuple[str, ...]] = ("idle", "talking")
    SUPPORTED_SUFFIXES: ClassVar[set[str]] = {".png", ".webp"}

    images: dict[str, str] = field(
        default_factory=lambda: {
            "idle": "",
            "talking": "",
            "blink": "",
            "talking_blink": "",
        }
    )

    def set_image(self, state: str, path: str | Path) -> None:
        self._validate_state(state)

        image_path = Path(path).expanduser().resolve()
        if not image_path.is_file():
            raise CharacterProjectError(f"No existe la imagen: {image_path}")

        if image_path.suffix.lower() not in self.SUPPORTED_SUFFIXES:
            raise CharacterProjectError(
                "Formato no compatible. Usa PNG o WebP."
            )

        self.images[state] = str(image_path)

    def clear_image(self, state: str) -> None:
        self._validate_state(state)
        self.images[state] = ""

    def has_image(self, state: str) -> bool:
        self._validate_state(state)
        value = self.images.get(state, "")
        return bool(value and Path(value).is_file())

    def is_ready(self) -> bool:
        return all(self.has_image(state) for state in self.REQUIRED_STATES)

    def has_any_image(self) -> bool:
        return any(bool(path) for path in self.images.values())

    def missing_files(self) -> list[str]:
        missing: list[str] = []
        for path in self.images.values():
            if path and not Path(path).is_file():
                missing.append(path)
        return missing

    def save(self, project_path: str | Path) -> Path:
        target = Path(project_path).expanduser()
        if target.suffix.lower() != ".json":
            target = target.with_suffix(".json")

        target = target.resolve()
        target.parent.mkdir(parents=True, exist_ok=True)

        portable_images: dict[str, str] = {}
        for state in self.STATES:
            raw = self.images.get(state, "")
            portable_images[state] = (
                self._portable_path(raw, target.parent) if raw else ""
            )

        payload = {
            "format": self.FORMAT,
            "version": self.VERSION,
            "images": portable_images,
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

        if not isinstance(payload, dict):
            raise CharacterProjectError("El archivo de proyecto no es válido.")

        if payload.get("format") != cls.FORMAT:
            raise CharacterProjectError(
                "El archivo no parece ser un proyecto de Lanfytuber."
            )

        if payload.get("version") != cls.VERSION:
            raise CharacterProjectError(
                f"Versión de proyecto no compatible: {payload.get('version')!r}"
            )

        raw_images = payload.get("images")
        if not isinstance(raw_images, dict):
            raise CharacterProjectError(
                "El proyecto no contiene una tabla de imágenes válida."
            )

        project = cls()
        for state in cls.STATES:
            raw = raw_images.get(state, "")
            if not raw:
                continue
            if not isinstance(raw, str):
                raise CharacterProjectError(
                    f"La ruta de imagen para {state!r} no es válida."
                )

            path = Path(raw)
            if not path.is_absolute():
                path = (source.parent / path).resolve()

            project.images[state] = str(path)

        return project

    @classmethod
    def _validate_state(cls, state: str) -> None:
        if state not in cls.STATES:
            raise CharacterProjectError(f"Estado desconocido: {state!r}")

    @staticmethod
    def _portable_path(raw: str, project_dir: Path) -> str:
        absolute = Path(raw).expanduser().resolve()
        try:
            relative = os.path.relpath(absolute, project_dir)
        except ValueError:
            return str(absolute)

        return Path(relative).as_posix()

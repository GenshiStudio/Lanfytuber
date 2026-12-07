from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from lanfytuber.core.character_project import (
    CharacterProject,
    CharacterProjectError,
)


class CharacterProjectTests(unittest.TestCase):
    def test_round_trip_uses_project_relative_paths(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            images = root / "images"
            images.mkdir()

            idle = images / "idle.png"
            talking = images / "talking.webp"
            idle.write_bytes(b"placeholder")
            talking.write_bytes(b"placeholder")

            project = CharacterProject()
            project.set_image("idle", idle)
            project.set_image("talking", talking)

            project_file = root / "character.json"
            project.save(project_file)

            payload = json.loads(project_file.read_text(encoding="utf-8"))
            self.assertFalse(Path(payload["images"]["idle"]).is_absolute())
            self.assertFalse(Path(payload["images"]["talking"]).is_absolute())

            loaded = CharacterProject.load(project_file)
            self.assertEqual(Path(loaded.images["idle"]), idle.resolve())
            self.assertEqual(Path(loaded.images["talking"]), talking.resolve())
            self.assertTrue(loaded.is_ready())

    def test_rejects_unknown_image_format(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "idle.jpg"
            path.write_bytes(b"placeholder")

            project = CharacterProject()
            with self.assertRaises(CharacterProjectError):
                project.set_image("idle", path)


if __name__ == "__main__":
    unittest.main()

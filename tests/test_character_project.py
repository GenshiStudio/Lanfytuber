from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from lanfytuber.core.character_project import CharacterProject


class CharacterProjectTests(unittest.TestCase):
    def test_clip_project_round_trip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            images = root / "images"
            images.mkdir()

            first = images / "01.png"
            second = images / "02.webp"
            first.write_bytes(b"placeholder")
            second.write_bytes(b"placeholder")

            project = CharacterProject()
            idle = project.add_clip("Idle A")
            project.set_clip_mode(idle.id, "idle")
            f1 = project.add_frame(idle.id, first, duration_ms=100)
            f2 = project.add_frame(idle.id, second, duration_ms=180)

            talk = project.add_clip("Talk A")
            project.set_clip_mode(talk.id, "talk")
            project.move_frame(f2.id, talk.id)

            project_file = project.save(root / "character.json")
            payload = json.loads(project_file.read_text(encoding="utf-8"))

            self.assertEqual(payload["version"], 2)
            self.assertFalse(Path(payload["clips"][0]["frames"][0]["path"]).is_absolute())

            loaded = CharacterProject.load(project_file)
            self.assertEqual(len(loaded.clips), 2)
            self.assertEqual(loaded.clips[0].mode, "idle")
            self.assertEqual(loaded.clips[1].mode, "talk")
            self.assertEqual(loaded.clips[0].frames[0].duration_ms, 100)
            self.assertEqual(Path(loaded.clips[1].frames[0].path), second.resolve())

    def test_reorder_frames_inside_one_clip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = []
            for name in ("1.png", "2.png", "3.png"):
                path = root / name
                path.write_bytes(b"x")
                paths.append(path)

            project = CharacterProject()
            clip = project.add_clip()
            frames = [project.add_frame(clip.id, path) for path in paths]

            project.move_frame(frames[2].id, clip.id, 0)
            self.assertEqual(
                [Path(frame.path).name for frame in clip.frames],
                ["3.png", "1.png", "2.png"],
            )


if __name__ == "__main__":
    unittest.main()

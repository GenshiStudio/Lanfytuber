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
            project.set_clip_cycles(idle.id, 3)
            project.set_clip_selection("random")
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
            self.assertEqual(loaded.clips[0].cycles, 3)
            self.assertEqual(loaded.clip_selection, "random")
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

            final_index = project.move_frame(frames[2].id, clip.id, 0)
            self.assertEqual(final_index, 0)
            self.assertEqual(
                [Path(frame.path).name for frame in clip.frames],
                ["3.png", "1.png", "2.png"],
            )

            final_index = project.move_frame(frames[2].id, clip.id, 3)
            self.assertEqual(final_index, 2)
            self.assertEqual(
                [Path(frame.path).name for frame in clip.frames],
                ["1.png", "2.png", "3.png"],
            )

    def test_reorder_root_clips_defines_sequential_pool_order(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / "frame.png"
            image.write_bytes(b"x")

            project = CharacterProject()

            idle_a = project.add_clip("Idle A")
            talk_a = project.add_clip("Talk A")
            idle_b = project.add_clip("Idle B")
            talk_b = project.add_clip("Talk B")

            project.set_clip_mode(idle_a.id, "idle")
            project.set_clip_mode(talk_a.id, "talk")
            project.set_clip_mode(idle_b.id, "idle")
            project.set_clip_mode(talk_b.id, "talk")

            for clip in (idle_a, talk_a, idle_b, talk_b):
                project.add_frame(clip.id, image)

            final_index = project.move_clip(idle_b.id, 0)

            self.assertEqual(final_index, 0)
            self.assertEqual(
                [clip.name for clip in project.clips],
                ["Idle B", "Idle A", "Talk A", "Talk B"],
            )
            self.assertEqual(
                [clip.name for clip in project.clips_for_mode("idle")],
                ["Idle B", "Idle A"],
            )

            final_index = project.move_clip(idle_b.id, 4)

            self.assertEqual(final_index, 3)
            self.assertEqual(
                [clip.name for clip in project.clips],
                ["Idle A", "Talk A", "Talk B", "Idle B"],
            )
            self.assertEqual(
                [clip.name for clip in project.clips_for_mode("idle")],
                ["Idle A", "Idle B"],
            )

            saved = project.save(root / "ordered.json")
            loaded = CharacterProject.load(saved)
            self.assertEqual(
                [clip.name for clip in loaded.clips],
                ["Idle A", "Talk A", "Talk B", "Idle B"],
            )

    def test_move_frame_between_clips_returns_target_index(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first_path = root / "a.png"
            second_path = root / "b.png"
            first_path.write_bytes(b"x")
            second_path.write_bytes(b"x")

            project = CharacterProject()
            source = project.add_clip("Source")
            target = project.add_clip("Target")

            first = project.add_frame(source.id, first_path)
            project.add_frame(target.id, second_path)

            final_index = project.move_frame(first.id, target.id, 1)

            self.assertEqual(final_index, 1)
            self.assertEqual(len(source.frames), 0)
            self.assertEqual(
                [Path(frame.path).name for frame in target.frames],
                ["b.png", "a.png"],
            )


    def test_duplicate_clip_copies_content_with_new_ids(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            first_path = root / "a.png"
            second_path = root / "b.png"
            first_path.write_bytes(b"x")
            second_path.write_bytes(b"x")

            project = CharacterProject()
            source = project.add_clip("Talk A")
            project.set_clip_mode(source.id, "talk")
            project.set_clip_cycles(source.id, 3)
            first = project.add_frame(
                source.id,
                first_path,
                duration_ms=120,
            )
            second = project.add_frame(
                source.id,
                second_path,
                duration_ms=400,
            )

            duplicate = project.duplicate_clip(source.id)

            self.assertEqual(project.clips[1].id, duplicate.id)
            self.assertEqual(duplicate.name, "Talk A copia")
            self.assertEqual(duplicate.mode, "talk")
            self.assertEqual(duplicate.cycles, 3)
            self.assertEqual(
                [frame.path for frame in duplicate.frames],
                [first.path, second.path],
            )
            self.assertEqual(
                [frame.duration_ms for frame in duplicate.frames],
                [120, 400],
            )
            self.assertNotEqual(duplicate.id, source.id)
            self.assertNotEqual(
                [frame.id for frame in duplicate.frames],
                [first.id, second.id],
            )


    def test_workflow_fingerprint_survives_external_rename(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            image = root / "frame.png"
            image.write_bytes(b"x")

            project = CharacterProject()
            clip = project.add_clip("Idle")
            project.set_clip_mode(clip.id, "idle")
            project.add_frame(clip.id, image)

            original = project.save(root / "workflow.json")
            original_fingerprint = CharacterProject.file_fingerprint(
                original
            )

            renamed = root / "workflow renombrado.json"
            original.rename(renamed)
            renamed_fingerprint = CharacterProject.file_fingerprint(
                renamed
            )

            self.assertTrue(original_fingerprint)
            self.assertEqual(
                original_fingerprint,
                renamed_fingerprint,
            )

            renamed.write_text("{broken", encoding="utf-8")
            self.assertEqual(
                CharacterProject.file_fingerprint(renamed),
                "",
            )

    def test_load_moved_project_resolves_assets_from_parent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            app_dir = root / "Lanfytuber"
            asset_dir = root / "Genshify" / "assets"
            app_dir.mkdir()
            asset_dir.mkdir(parents=True)

            image = asset_dir / "frame.png"
            image.write_bytes(b"x")

            payload = {
                "format": CharacterProject.FORMAT,
                "version": CharacterProject.VERSION,
                "clip_selection": "random",
                "clips": [
                    {
                        "id": "clip_test",
                        "name": "Legacy moved",
                        "mode": "idle",
                        "cycles": 2,
                        "frames": [
                            {
                                "id": "frame_test",
                                "path": "Genshify/assets/frame.png",
                                "duration_ms": 400,
                            }
                        ],
                    }
                ],
            }

            project_file = app_dir / "character.json"
            project_file.write_text(
                json.dumps(payload),
                encoding="utf-8",
            )

            loaded = CharacterProject.load(project_file)
            self.assertEqual(
                Path(loaded.clips[0].frames[0].path),
                image.resolve(),
            )

            saved = loaded.save(project_file)
            saved_payload = json.loads(saved.read_text(encoding="utf-8"))
            self.assertEqual(
                saved_payload["clips"][0]["frames"][0]["path"],
                "../Genshify/assets/frame.png",
            )


if __name__ == "__main__":
    unittest.main()

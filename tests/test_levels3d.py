"""Тесты библиотеки 3D-уровней и предпросмотра куба."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.grid3d import Puzzle3D, validate_cube
from data.levels3d import Level3DLibrary, get_library3d


class LibraryTests(unittest.TestCase):
    def test_builtin_levels_loaded(self):
        library = get_library3d()
        puzzles = library.builtin()
        self.assertGreaterEqual(len(puzzles), 8)
        self.assertEqual(library.errors, [])

    def test_filters(self):
        library = get_library3d()
        sizes = library.sizes()
        self.assertIn(4, sizes)
        self.assertIn(5, sizes)
        four = library.filter(size=4)
        self.assertTrue(four)
        self.assertTrue(all(puzzle.size == 4 for puzzle in four))
        hard = library.filter(difficulty="hard")
        self.assertTrue(all(puzzle.difficulty == "hard" for puzzle in hard))

    def test_all_levels_valid(self):
        for puzzle in get_library3d().builtin():
            with self.subTest(level=puzzle.id):
                self.assertEqual(validate_cube(puzzle), [])
                self.assertTrue(puzzle.title_key.startswith("level3d."))

    def test_next_level(self):
        library = get_library3d()
        ordered = library.builtin()
        following = library.next_level(ordered[0].id)
        self.assertIsNotNone(following)
        self.assertNotEqual(following.id, ordered[0].id)

    def test_load_from_directory(self):
        puzzle = Puzzle3D(
            id="tmp",
            size=2,
            solution=(((True, False), (False, True)), ((False, True), (True, False))),
        )
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "tmp.json"
            path.write_text(json.dumps(puzzle.to_dict()), encoding="utf-8")
            library = Level3DLibrary(Path(folder))
            library.load()
            self.assertEqual(len(library.builtin()), 1)
            self.assertEqual(library.get("tmp").solution, puzzle.solution)

    def test_broken_file_is_reported(self):
        with tempfile.TemporaryDirectory() as folder:
            (Path(folder) / "bad.json").write_text("{не json", encoding="utf-8")
            library = Level3DLibrary(Path(folder))
            library.load()
            self.assertEqual(library.builtin(), [])
            self.assertEqual(len(library.errors), 1)

    def test_add_generated_in_memory(self):
        library = Level3DLibrary(Path(tempfile.gettempdir()) / "no-such-levels3d")
        library.load()
        puzzle = Puzzle3D(
            id="gen",
            size=2,
            solution=(((True, False), (False, True)), ((False, True), (True, False))),
            source="generated",
        )
        library.add_generated(puzzle, persist=False)
        self.assertEqual(library.count()["generated"], 1)
        self.assertIs(library.get("gen"), puzzle)
        library.clear_generated(remove_files=False)
        self.assertEqual(library.generated(), [])


if __name__ == "__main__":
    unittest.main()

"""Тесты каталога уровней, прогресса и генератора."""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.generator import generate_puzzle, generate_solution
from core.solver import count_solutions, is_solved_by_logic
from data.levels.levels import LevelLibrary
from data.progress import Progress


class BuiltinLevelTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.library = LevelLibrary()
        cls.library.load()

    def test_levels_loaded(self):
        self.assertGreaterEqual(len(self.library.builtin()), 10)
        self.assertEqual(self.library.errors, [])

    def test_every_level_is_logic_solvable_and_unique(self):
        for puzzle in self.library.builtin():
            with self.subTest(level=puzzle.id):
                self.assertTrue(is_solved_by_logic(puzzle.row_clues, puzzle.col_clues))
                self.assertEqual(count_solutions(puzzle, limit=2, max_nodes=400_000), 1)

    def test_sizes_present(self):
        self.assertEqual(sorted(self.library.sizes()), [5, 10, 15])

    def test_square_grids(self):
        for puzzle in self.library.builtin():
            self.assertEqual(puzzle.rows, puzzle.cols)

    def test_filter(self):
        medium = self.library.filter(difficulty="medium")
        self.assertTrue(medium)
        self.assertTrue(all(p.difficulty == "medium" for p in medium))

    def test_next_level(self):
        first = self.library.builtin()[0]
        nxt = self.library.next_level(first.id)
        self.assertIsNotNone(nxt)
        self.assertNotEqual(nxt.id, first.id)


class GeneratorTests(unittest.TestCase):
    def test_generate_deterministic(self):
        a = generate_puzzle(5, "easy", seed=7)
        b = generate_puzzle(5, "easy", seed=7)
        self.assertEqual(a.solution, b.solution)

    def test_generated_is_solvable(self):
        puzzle = generate_puzzle(10, "medium", seed=11)
        self.assertTrue(is_solved_by_logic(puzzle.row_clues, puzzle.col_clues))
        self.assertEqual(count_solutions(puzzle, limit=2, max_nodes=200_000), 1)

    def test_generate_solution_shape(self):
        solution = generate_solution(8, 6, "hard", rng=__import__("random").Random(3))
        self.assertEqual(len(solution), 8)
        self.assertTrue(all(len(row) == 6 for row in solution))

    def test_all_difficulties(self):
        for difficulty in ("easy", "medium", "hard"):
            with self.subTest(difficulty=difficulty):
                puzzle = generate_puzzle(7, difficulty, seed=5)
                self.assertTrue(is_solved_by_logic(puzzle.row_clues, puzzle.col_clues))


class LibraryStorageTests(unittest.TestCase):
    def test_add_and_filter_generated(self):
        library = LevelLibrary()
        library.load()
        puzzle = generate_puzzle(5, "easy", seed=1)
        puzzle.id = "gen-test-1"
        with tempfile.TemporaryDirectory() as tmp:
            # Не пишем на диск: проверяем только память.
            library.add_generated(puzzle, persist=False)
            self.assertEqual(library.count()["generated"], 1)
            generated = library.filter(source="generated")
            self.assertEqual([p.id for p in generated], ["gen-test-1"])
            library.clear_generated(remove_files=False)
            self.assertEqual(library.count()["generated"], 0)


class ProgressTests(unittest.TestCase):
    def test_record_and_best(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            progress = Progress(path)
            self.assertTrue(progress.record("a", 90.4, hints=2, errors=1))
            self.assertEqual(progress.best_time("a"), 90)
            self.assertFalse(progress.record("a", 120, hints=0, errors=0))
            self.assertEqual(progress.best_time("a"), 90)
            self.assertTrue(progress.record("a", 60, hints=0, errors=0))
            self.assertEqual(progress.best_time("a"), 60)

    def test_persistence(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            first = Progress(path)
            first.record("lvl", 42)
            second = Progress(path)
            self.assertEqual(second.best_time("lvl"), 42)
            self.assertTrue(second.is_solved("lvl"))

    def test_broken_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            path.write_text("{not json", encoding="utf-8")
            progress = Progress(path)
            self.assertIsNone(progress.best_time("x"))

    def test_clear_generated(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "progress.json"
            progress = Progress(path)
            progress.record("gen-1", 10)
            progress.record("builtin-1", 20)
            progress.clear_generated()
            self.assertIsNone(progress.best_time("gen-1"))
            self.assertEqual(progress.best_time("builtin-1"), 20)


if __name__ == "__main__":
    unittest.main()

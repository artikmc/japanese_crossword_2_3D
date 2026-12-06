"""Тесты генератора 3D и 3D-интерфейса (на заглушке tkinter при её отсутствии)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.generator3d import generate_puzzle3d, generate_solution3d
from ai.hints3d import chips_left, reveal_cell3d, suggest_hint3d
from core.grid3d import Board3D, Cell3D, Puzzle3D, validate_cube
from core.solver3d import count_solutions3d, exposed_logic_solvable, is_solved_by_logic3d


class GeneratorTests(unittest.TestCase):
    def test_deterministic_with_seed(self):
        first = generate_puzzle3d(4, "medium", seed=11)
        second = generate_puzzle3d(4, "medium", seed=11)
        self.assertEqual(first.solution, second.solution)

    def test_generated_levels_are_playable(self):
        for size in (4, 5):
            for difficulty in ("easy", "medium", "hard"):
                with self.subTest(size=size, difficulty=difficulty):
                    puzzle = generate_puzzle3d(size, difficulty, seed=3)
                    self.assertEqual(validate_cube(puzzle), [])
                    self.assertTrue(is_solved_by_logic3d(puzzle))
                    self.assertTrue(exposed_logic_solvable(puzzle))

    def test_generated_levels_unique_up_to_5(self):
        for size in (4, 5):
            with self.subTest(size=size):
                puzzle = generate_puzzle3d(size, "easy", seed=5)
                self.assertEqual(count_solutions3d(puzzle, limit=2, max_nodes=30_000), 1)

    def test_solution_shape(self):
        layers = generate_solution3d(5, "hard", seed=2)
        self.assertEqual(len(layers), 5)
        for layer in layers:
            self.assertEqual(len(layer), 5)
            for row in layer:
                self.assertEqual(len(row), 5)

    def test_generated_roundtrip(self):
        puzzle = generate_puzzle3d(4, "medium", seed=9)
        restored = Puzzle3D.from_dict(puzzle.to_dict())
        self.assertEqual(restored.solution, puzzle.solution)

    def test_difficulty_changes_density(self):
        easy = generate_puzzle3d(5, "easy", seed=1)
        hard = generate_puzzle3d(5, "hard", seed=1)
        self.assertLess(easy.filled_count, hard.filled_count)


class HintTests(unittest.TestCase):
    def setUp(self):
        self.puzzle = generate_puzzle3d(4, "medium", seed=4)
        self.board = Board3D(self.puzzle)

    def test_hint_found_and_exposed(self):
        hint = suggest_hint3d(self.puzzle, self.board)
        self.assertTrue(hint.found)
        for cell in hint.cells:
            self.assertTrue(self.board.is_exposed(*cell))
            self.assertFalse(self.puzzle.solution[cell[2]][cell[1]][cell[0]])
        self.assertIn(hint.axis, ("x", "y", "z"))

    def test_reveal_cell_chips_something(self):
        cell, key = reveal_cell3d(self.puzzle, self.board)
        self.assertIsNotNone(cell)
        self.assertIn(key, ("hint3d.cell_open", "hint3d.cell_restore"))
        self.assertGreater(self.board.chips_total, 0)

    def test_chips_left(self):
        total = self.puzzle.empty_count
        self.assertEqual(chips_left(self.puzzle, self.board), total)
        hint = suggest_hint3d(self.puzzle, self.board)
        for cell in hint.cells:
            self.board.chip(*cell)
        self.assertLess(chips_left(self.puzzle, self.board), total)


class Ui3DTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from tests import tk_stub

        tk_stub.install()
        from ui.app import App

        try:
            cls.app = App()
        except Exception as error:  # настоящий Tk без дисплея
            raise unittest.SkipTest(f"Нет графической среды: {error}")

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass

    def test_levels_window(self):
        self.app.show_levels3d()
        window = self.app.levels3d_window
        self.assertIsNotNone(window)
        self.assertGreaterEqual(len(window._cards), 5)
        window.apply_language()
        window.apply_theme(self.app.theme)

    def test_game_builds_and_draws(self):
        puzzle = self.app.library3d.get("cube_gem_4")
        self.app.start_level3d(puzzle)
        game = self.app.game3d
        self.assertIsNotNone(game)
        game._draw_board()
        self.assertTrue(game._scene.faces)
        game.apply_theme(self.app.theme)
        game.apply_language()

    def test_click_chips_exposed_block(self):
        puzzle = self.app.library3d.get("cube_gem_4")
        self.app.start_level3d(puzzle)
        game = self.app.game3d
        # Центр холста в изометрии — передняя грань куба.
        game._commit_click(game._camera.cx, game._camera.cy)
        self.assertGreater(game.board.chips_total, 0)

    def test_hint_and_undo(self):
        puzzle = self.app.library3d.get("cube_gem_4")
        self.app.start_level3d(puzzle)
        game = self.app.game3d
        game._on_hint()
        self.assertTrue(game.hint_cells)
        game._on_reveal_cell()
        self.assertGreater(game.board.chips_total, 0)
        game._on_undo()
        game._on_check()

    def test_restart_and_snapshot(self):
        puzzle = self.app.library3d.get("cube_gem_4")
        self.app.start_level3d(puzzle)
        game = self.app.game3d
        game._commit_click(game._camera.cx, game._camera.cy)
        self.assertGreater(game.board.chips_total, 0)
        game._on_undo()
        self.assertEqual(game.board.chips_total, 0)
        game._on_restart()
        self.assertEqual(game.board.chips_total, 0)

    def test_solved_overlay(self):
        puzzle = self.app.library3d.get("cube_gem_4")
        self.app.start_level3d(puzzle)
        game = self.app.game3d
        for z in range(puzzle.size):
            for y in range(puzzle.size):
                for x in range(puzzle.size):
                    if not puzzle.solution[z][y][x]:
                        game.board.grid[z][y][x] = Cell3D.CHIPPED
        game._after_change()
        self.assertTrue(game.finished)

    def test_generate_level3d(self):
        puzzle = self.app.generate_level3d(4, "easy", persist=False)
        self.assertIsNotNone(puzzle)
        self.assertEqual(puzzle.size, 4)
        self.assertEqual(puzzle.source, "generated")


if __name__ == "__main__":
    unittest.main()

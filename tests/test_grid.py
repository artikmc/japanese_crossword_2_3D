"""Тесты модели сетки и проверки победы."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.grid import Board, CellState, Puzzle, clues_from_solution, compute_line_clues, random_solution


class LineClueTests(unittest.TestCase):
    def test_empty_line(self):
        self.assertEqual(compute_line_clues([False] * 5), ())

    def test_full_line(self):
        self.assertEqual(compute_line_clues([True] * 5), (5,))

    def test_blocks(self):
        self.assertEqual(compute_line_clues([1, 1, 0, 1, 0, 0, 1]), (2, 1, 1))
        self.assertEqual(compute_line_clues([0, 1, 0, 1, 1, 1, 0]), (1, 3))

    def test_clues_from_solution(self):
        solution = [(1, 0, 1), (1, 1, 1), (0, 0, 1)]
        rows, cols = clues_from_solution(solution)
        self.assertEqual(rows, [(1, 1), (3,), (1,)])
        self.assertEqual(cols, [(2,), (1,), (3,)])


class PuzzleTests(unittest.TestCase):
    def setUp(self):
        rows = ["10101", "01010", "11111", "01010", "10101"]
        self.puzzle = Puzzle(
            id="t", rows=5, cols=5,
            solution=tuple(tuple(ch == "1" for ch in row) for row in rows),
        )

    def test_parsing(self):
        self.assertEqual(self.puzzle.rows, 5)
        self.assertEqual(self.puzzle.cols, 5)
        self.assertEqual(self.puzzle.row_clues[0], (1, 1, 1))
        self.assertEqual(self.puzzle.filled_count, 15)

    def test_from_dict_strings(self):
        data = {"id": "x", "solution": ["10", "01"]}
        puzzle = Puzzle.from_dict(data)
        self.assertEqual(puzzle.rows, 2)
        self.assertEqual(puzzle.row_clues, [(1,), (1,)])
        self.assertEqual(puzzle.col_clues, [(1,), (1,)])

    def test_from_dict_bad_characters(self):
        with self.assertRaises(ValueError):
            Puzzle.from_dict({"id": "x", "solution": ["1a", "01"]})

    def test_ragged_solution(self):
        with self.assertRaises(ValueError):
            Puzzle(id="x", rows=2, cols=2, solution=((True, False), (True,)))

    def test_roundtrip(self):
        data = self.puzzle.to_dict()
        restored = Puzzle.from_dict(data)
        self.assertEqual(restored.solution, self.puzzle.solution)
        self.assertEqual(restored.row_clues, self.puzzle.row_clues)


class BoardTests(unittest.TestCase):
    def setUp(self):
        rows = ["10", "01"]
        self.puzzle = Puzzle(
            id="t", rows=2, cols=2,
            solution=tuple(tuple(ch == "1" for ch in row) for row in rows),
        )
        self.board = Board(self.puzzle)

    def test_toggle_cycle(self):
        self.assertEqual(self.board.toggle(0, 0), CellState.FILLED)
        self.assertEqual(self.board.toggle(0, 0), CellState.MARK)
        self.assertEqual(self.board.toggle(0, 0), CellState.EMPTY)
        self.assertEqual(self.board.filled_total, 0)

    def test_paint_counts(self):
        self.board.paint(0, 0, CellState.FILLED)
        self.board.paint(0, 1, CellState.MARK)
        self.assertEqual(self.board.filled_total, 1)
        self.assertEqual(self.board.marks_total, 1)
        self.board.paint(0, 0, CellState.EMPTY)
        self.assertEqual(self.board.filled_total, 0)

    def test_wrong_cells(self):
        self.board.paint(0, 1, CellState.FILLED)
        self.assertEqual(self.board.wrong_cells(), [(0, 1)])
        self.board.paint(0, 0, CellState.FILLED)
        self.assertEqual(self.board.wrong_cells(), [(0, 1)])

    def test_solved(self):
        self.board.paint(0, 0, CellState.FILLED)
        self.board.paint(1, 1, CellState.FILLED)
        self.assertTrue(self.board.is_solved())
        self.assertAlmostEqual(self.board.progress(), 1.0)

    def test_marks_do_not_count_as_solved(self):
        self.board.paint(0, 1, CellState.MARK)
        self.board.paint(1, 0, CellState.MARK)
        self.assertFalse(self.board.is_solved())

    def test_reveal_cell(self):
        self.assertTrue(self.board.reveal_cell(0, 1))
        self.assertEqual(self.board.get(0, 1), CellState.MARK)
        self.assertFalse(self.board.reveal_cell(0, 1))

    def test_auto_cross_line(self):
        board = Board(Puzzle(id="t", rows=3, cols=3, solution=(
            (True, True, True), (False, False, False), (False, False, False))))
        # Верхняя строка собрана целиком — остальные клетки не в ней.
        board.paint(0, 0, CellState.FILLED)
        board.paint(0, 1, CellState.FILLED)
        board.paint(0, 2, CellState.FILLED)
        changed = board.auto_cross_line(0, 0)
        self.assertIn((1, 0), changed)
        self.assertEqual(board.get(1, 0), CellState.MARK)

    def test_snapshot_restore(self):
        self.board.paint(0, 0, CellState.FILLED)
        snapshot = self.board.snapshot()
        self.board.paint(1, 1, CellState.FILLED)
        self.board.restore(snapshot)
        self.assertEqual(self.board.filled_total, 1)
        self.assertEqual(self.board.get(1, 1), CellState.EMPTY)


class RandomSolutionTests(unittest.TestCase):
    def test_deterministic_with_seed(self):
        a = random_solution(6, 6, rng=__import__("random").Random(1))
        b = random_solution(6, 6, rng=__import__("random").Random(1))
        self.assertEqual(a, b)

    def test_symmetry_x(self):
        grid = random_solution(7, 7, symmetry="x")
        for row in grid:
            self.assertEqual(row, list(reversed(row)))

    def test_has_filled_cells(self):
        grid = random_solution(5, 5, symmetry=None)
        self.assertTrue(any(any(row) for row in grid))


if __name__ == "__main__":
    unittest.main()

"""Тесты решателя и подсказок."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.hints import line_progress, reveal_best_cell, reveal_line, suggest_hint
from core.grid import Board, Puzzle
from core.solver import (
    CAN_EMPTY,
    CAN_FILL,
    UNKNOWN,
    count_solutions,
    is_solved_by_logic,
    line_is_valid,
    line_mask,
    placements,
    solve_grid,
)


class PlacementTests(unittest.TestCase):
    def test_single_block(self):
        self.assertEqual(placements((3,), 5), [((0, 3),), ((1, 3),), ((2, 3),)])

    def test_two_blocks(self):
        result = placements((1, 1), 3)
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0], ((0, 1), (2, 1)))

    def test_empty_clue(self):
        self.assertEqual(placements((), 4), [tuple()])

    def test_impossible(self):
        self.assertEqual(placements((4, 4), 7), [])

    def test_count_matches(self):
        # (2,) в линии 4: варианты 0-1, 1-2, 2-3
        self.assertEqual(len(placements((2,), 4)), 3)


class MaskTests(unittest.TestCase):
    def test_empty_clue_marks_all_empty(self):
        self.assertEqual(line_mask((), [UNKNOWN] * 3), [CAN_EMPTY] * 3)

    def test_full_line(self):
        self.assertEqual(line_mask((4,), [UNKNOWN] * 4), [CAN_FILL] * 4)

    def test_forced_middle(self):
        # (4,) в линии 5: средняя клетка закрашена всегда, крайние — нет.
        mask = line_mask((4,), [UNKNOWN] * 5)
        self.assertEqual(mask[2], CAN_FILL)
        self.assertEqual(mask[0], UNKNOWN)
        self.assertEqual(mask[4], UNKNOWN)

    def test_conflicting_known(self):
        # Известно, что клетка 0 пуста, а блок 3 в линии 3 требует её заполнения.
        mask = line_mask((3,), [CAN_EMPTY, UNKNOWN, UNKNOWN])
        self.assertFalse(line_is_valid((3,), [CAN_EMPTY, UNKNOWN, UNKNOWN]))


class SolverTests(unittest.TestCase):
    def test_solves_simple(self):
        solution = ((True, True, False), (False, True, False), (False, True, False))
        puzzle = Puzzle(id="t", rows=3, cols=3, solution=solution)
        self.assertTrue(is_solved_by_logic(puzzle.row_clues, puzzle.col_clues))
        grid = solve_grid(puzzle.row_clues, puzzle.col_clues)
        self.assertEqual(grid, [list(row) for row in solution])

    def test_unique_solution(self):
        # Строки (2,), (1,); столбцы (1,), (2,) — решение единственно.
        solution = ((True, True), (False, True))
        puzzle = Puzzle(id="t", rows=2, cols=2, solution=solution)
        self.assertEqual(count_solutions(puzzle, limit=3), 1)

    def test_diagonal_is_ambiguous(self):
        solution = ((True, False), (False, True))
        puzzle = Puzzle(id="t", rows=2, cols=2, solution=solution)
        self.assertEqual(count_solutions(puzzle, limit=3), 2)

    def test_multiple_solutions(self):
        # Две одиночные клетки по диагонали дают 2 решения.
        solution = ((True, False, False), (False, False, False), (False, False, True))
        puzzle = Puzzle(id="t", rows=3, cols=3, solution=solution)
        self.assertGreaterEqual(count_solutions(puzzle, limit=5), 2)

    def test_single_cell_is_unique(self):
        # Пустые вторая строка и второй столбец загоняют клетку в угол.
        puzzle = Puzzle(id="t", rows=2, cols=2, solution=((True, False), (False, False)))
        self.assertEqual(count_solutions(puzzle, limit=5), 1)


class HintTests(unittest.TestCase):
    def _puzzle(self):
        # Крест 5×5, решается логикой.
        rows = ["00100", "00100", "11111", "00100", "00100"]
        return Puzzle(id="t", rows=5, cols=5, solution=tuple(tuple(ch == "1" for ch in row) for row in rows))

    def test_hint_points_to_row(self):
        board = Board(self._puzzle())
        hint = suggest_hint(board)
        self.assertTrue(hint.found)
        self.assertIn(hint.orientation, ("row", "col"))
        self.assertTrue(hint.cells)

    def test_hint_on_full_board_marks_only_empty_cells(self):
        puzzle = self._puzzle()
        board = Board(puzzle)
        for r in range(5):
            for c in range(5):
                if puzzle.solution[r][c]:
                    board.paint(r, c, 1)
        hint = suggest_hint(board)
        # Выводить закрашенные клетки больше нечего: остались только пустые.
        for row, col in hint.cells:
            self.assertFalse(puzzle.solution[row][col])
        self.assertEqual(reveal_best_cell(board).found, True)

    def test_reveal_best_cell(self):
        board = Board(self._puzzle())
        result = reveal_best_cell(board)
        self.assertTrue(result.found)
        row, col = result.cells[0]
        self.assertEqual(board.get(row, col) != 0, True)

    def test_reveal_line(self):
        board = Board(self._puzzle())
        result = reveal_line(board, "row", 2)
        self.assertTrue(result.found)
        self.assertEqual(len(result.cells), 5)
        self.assertEqual([board.get(2, c) for c in range(5)], [1, 1, 1, 1, 1])

    def test_reveal_line_bad_index(self):
        board = Board(self._puzzle())
        self.assertFalse(reveal_line(board, "row", 99).found)

    def test_line_progress(self):
        puzzle = self._puzzle()
        board = Board(puzzle)
        self.assertFalse(line_progress(board, "row", 2))
        for c in range(5):
            board.paint(2, c, 1)
        self.assertTrue(line_progress(board, "row", 2))


if __name__ == "__main__":
    unittest.main()

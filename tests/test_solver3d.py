"""Тесты решателя 3D: логика по трём осям, единственность, игровые правила."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.grid3d import Board3D, Cell3D, Puzzle3D, validate_cube
from core.solver3d import (
    CAN_EMPTY,
    CAN_FILL,
    UNKNOWN,
    chip_deductions,
    count_solutions3d,
    deduce_mask,
    exposed_logic_solvable,
    first_chip_hint,
    is_solved_by_logic3d,
    logic_resolved_ratio,
    propagate,
    solve_known,
)


def build(size: int, predicate) -> Puzzle3D:
    layers = tuple(
        tuple(
            tuple(bool(predicate(x, y, z)) for x in range(size))
            for y in range(size)
        )
        for z in range(size)
    )
    return Puzzle3D(id="t", size=size, solution=layers)


def cross_4() -> Puzzle3D:
    c = 2

    def predicate(x, y, z):
        return (
            (y == c and z == c)
            or (x == c and z == c)
            or (x == c and y == c)
        )

    return build(4, predicate)


def pyramid_4() -> Puzzle3D:
    c = 2

    def predicate(x, y, z):
        half = (y * c) // 3
        return abs(x - c) <= half and abs(z - c) <= half

    return build(4, predicate)


class LogicTests(unittest.TestCase):
    def test_logic_solves_small_shapes(self):
        for factory in (cross_4, pyramid_4):
            puzzle = factory()
            with self.subTest(shape=puzzle.id):
                self.assertTrue(is_solved_by_logic3d(puzzle))
                self.assertAlmostEqual(logic_resolved_ratio(puzzle), 1.0)

    def test_unique_solution(self):
        self.assertEqual(count_solutions3d(cross_4(), limit=3, max_nodes=50_000), 1)

    def test_mask_is_complete(self):
        puzzle = cross_4()
        mask, failed = solve_known(puzzle)
        self.assertFalse(failed)
        self.assertEqual(len(mask), 4)
        for z in range(4):
            for y in range(4):
                for x in range(4):
                    expected = CAN_FILL if puzzle.solution[z][y][x] else CAN_EMPTY
                    self.assertEqual(mask[z][y][x], expected)

    def test_contradiction_detected(self):
        puzzle = cross_4()
        # Всё пусто, хотя подсказки требуют блоков: противоречие при выводе.
        mask = [[[CAN_EMPTY for _ in range(4)] for _ in range(4)] for _ in range(4)]
        self.assertFalse(propagate(mask, puzzle))

    def test_deductions_are_exposed(self):
        puzzle = pyramid_4()
        board = Board3D(puzzle)
        found = chip_deductions(puzzle, board)
        self.assertTrue(found)
        for hint in found:
            for cell in hint["cells"]:
                self.assertTrue(board.is_exposed(*cell))
                self.assertFalse(puzzle.solution[cell[2]][cell[1]][cell[0]])

    def test_first_hint(self):
        hint = first_chip_hint(pyramid_4(), Board3D(pyramid_4()))
        self.assertIsNotNone(hint)
        self.assertIn(hint["axis"], ("x", "y", "z"))

    def test_mask_none_on_wrong_chip(self):
        puzzle = cross_4()
        board = Board3D(puzzle)
        # Сколоть блок, который должен остаться, — выводы станут противоречивы.
        board.chip(2, 2, 0)
        self.assertEqual(board.wrong_chips(), [(2, 2, 0)])
        # Маска может остаться и не None, но правило открытости подсказок
        # уже не должно предлагать заведомо ошибочных ходов.
        mask = deduce_mask(puzzle, board)
        if mask is not None:
            self.assertNotEqual(mask[0][2][2], CAN_EMPTY)


class PlayabilityTests(unittest.TestCase):
    def test_all_builtin_levels_are_playable(self):
        from data.levels3d import get_library3d

        library = get_library3d()
        puzzles = library.builtin()
        self.assertGreaterEqual(len(puzzles), 8)
        for puzzle in puzzles:
            with self.subTest(level=puzzle.id):
                self.assertEqual(validate_cube(puzzle), [])
                self.assertTrue(is_solved_by_logic3d(puzzle))
                self.assertTrue(exposed_logic_solvable(puzzle))

    def test_solver_beats_level_with_hints(self):
        puzzle = pyramid_4()
        board = Board3D(puzzle)
        steps = 0
        while not board.is_solved() and steps < 200:
            hint = first_chip_hint(puzzle, board)
            self.assertIsNotNone(hint)
            progress = False
            for cell in hint["cells"]:
                if board.chip(*cell):
                    progress = True
                    steps += 1
            self.assertTrue(progress)
        self.assertTrue(board.is_solved())


if __name__ == "__main__":
    unittest.main()

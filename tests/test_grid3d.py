"""Тесты модели трёхмерного кроссворда: подсказки, доска, правила игры."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core.grid3d import (
    AXES,
    Board3D,
    Cell3D,
    Puzzle3D,
    clues_x,
    clues_y,
    clues_z,
    has_enclosed_cavities,
    line_cells,
    lines_through,
    normalize_layers,
    validate_cube,
)


def puzzle_3():
    """3³: единственный блок в центре."""
    layers = [
        ["000", "000", "000"],
        ["000", "010", "000"],
        ["000", "000", "000"],
    ]
    return Puzzle3D(
        id="center",
        size=3,
        solution=tuple(tuple(tuple(ch == "1" for ch in row) for row in layer) for layer in layers),
    )


def solid_cube(n: int) -> Puzzle3D:
    layers = [["1" * n for _ in range(n)] for _ in range(n)]
    return Puzzle3D(
        id="solid",
        size=n,
        solution=tuple(tuple(tuple(ch == "1" for ch in row) for row in layer) for layer in layers),
    )


def corner_block() -> Puzzle3D:
    """3³: блоки в углу и в центре — угол можно сколоть по ошибке."""
    layers = [["000", "000", "000"] for _ in range(3)]
    layers[0] = ["100", "000", "000"]
    layers[1] = ["000", "010", "000"]
    return Puzzle3D(
        id="corner",
        size=3,
        solution=tuple(tuple(tuple(ch == "1" for ch in row) for row in layer) for layer in layers),
    )


class ClueTests(unittest.TestCase):
    def test_three_axis_clues_of_center_block(self):
        puzzle = puzzle_3()
        self.assertEqual(puzzle.filled_count, 1)
        self.assertEqual(puzzle.empty_count, 26)
        # Линия вдоль x на слое z=1, строке y=1 проходит через центр.
        self.assertEqual(puzzle.x_clues[1][1], (1,))
        self.assertEqual(puzzle.y_clues[1][1], (1,))
        self.assertEqual(puzzle.z_clues[1][1], (1,))
        # Крайняя линия пуста.
        self.assertEqual(puzzle.x_clues[0][0], ())

    def test_clue_families_match_solution(self):
        puzzle = puzzle_3()
        self.assertEqual(clues_x(puzzle.solution), [list(row) for row in puzzle.x_clues])
        self.assertEqual(clues_y(puzzle.solution), [list(row) for row in puzzle.y_clues])
        self.assertEqual(clues_z(puzzle.solution), [list(row) for row in puzzle.z_clues])

    def test_line_cells_cover_cube(self):
        cells = set()
        for axis in AXES:
            for i in range(3):
                for j in range(3):
                    for cell in line_cells(axis, i, j, 3):
                        cells.add(cell)
        self.assertEqual(len(cells), 27)

    def test_lines_through(self):
        self.assertEqual(
            lines_through((1, 2, 0)),
            (("x", 2, 0), ("y", 1, 0), ("z", 1, 2)),
        )


class ParsingTests(unittest.TestCase):
    def test_normalize_rejects_ragged(self):
        with self.assertRaises(ValueError):
            normalize_layers([["010", "111"], ["000", "000"]])
        with self.assertRaises(ValueError):
            normalize_layers([["010", "11"], ["000", "000"]])

    def test_roundtrip(self):
        puzzle = puzzle_3()
        data = puzzle.to_dict()
        restored = Puzzle3D.from_dict(data)
        self.assertEqual(restored.solution, puzzle.solution)
        self.assertEqual(restored.size, 3)
        self.assertEqual(restored.x_clues, puzzle.x_clues)

    def test_size_mismatch(self):
        with self.assertRaises(ValueError):
            Puzzle3D.from_dict({"id": "x", "size": 4, "layers": [["00", "00"], ["00", "00"]]})

    def test_bad_characters(self):
        with self.assertRaises(ValueError):
            Puzzle3D.from_dict({"layers": [["0a", "00"], ["00", "00"]]})

    def test_too_large(self):
        layers = [[["1"] * 9 for _ in range(9)] for _ in range(9)]
        with self.assertRaises(ValueError):
            Puzzle3D(id="big", size=9, solution=tuple(tuple(tuple(bool(v) for v in r) for r in lay) for lay in layers))


class BoardTests(unittest.TestCase):
    def setUp(self):
        self.puzzle = puzzle_3()
        self.board = Board3D(self.puzzle)

    def test_outer_cells_exposed_center_not(self):
        self.assertTrue(self.board.is_exposed(0, 0, 0))
        self.assertFalse(self.board.is_exposed(1, 1, 1))

    def test_cannot_chip_enclosed_cell(self):
        self.assertFalse(self.board.chip(1, 1, 1))
        self.assertEqual(self.board.chips_total, 0)

    def test_chip_opens_neighbour(self):
        self.assertTrue(self.board.chip(1, 1, 0))
        # За центром теперь открыта грань со стороны z=0.
        self.assertTrue(self.board.is_exposed(1, 1, 1))

    def test_restore_returns_block(self):
        self.board.chip(0, 0, 0)
        self.assertEqual(self.board.get(0, 0, 0), Cell3D.CHIPPED)
        self.assertTrue(self.board.restore(0, 0, 0))
        self.assertEqual(self.board.get(0, 0, 0), Cell3D.SOLID)
        self.assertEqual(self.board.chips_total, 0)
        self.assertFalse(self.board.restore(0, 0, 0))

    def test_wrong_chips(self):
        board = Board3D(corner_block())
        board.chip(0, 0, 0)
        self.assertEqual(board.wrong_chips(), [(0, 0, 0)])
        self.assertEqual(board.correct_chips(), 0)

    def test_solved_requires_all_empty_chipped(self):
        self.assertFalse(self.board.is_solved())
        self.assertEqual(self.board.progress(), 0.0)
        for z in range(3):
            for y in range(3):
                for x in range(3):
                    if not self.puzzle.solution[z][y][x]:
                        self.board.grid[z][y][x] = Cell3D.CHIPPED
        self.assertTrue(self.board.is_solved())
        self.assertEqual(self.board.progress(), 1.0)
        self.assertEqual(self.board.wrong_chips(), [])

    def test_line_done(self):
        self.assertFalse(self.board.line_done("x", 1, 1))
        # Сколоть всю линию x на слое z=1, кроме центральной клетки.
        for x in (0, 2):
            self.board.chip(x, 1, 1)
        self.assertTrue(self.board.line_done("x", 1, 1))

    def test_snapshot_restore(self):
        self.board.chip(0, 0, 0)
        snapshot = self.board.snapshot()
        self.board.chip(1, 0, 0)
        self.board.restore_snapshot(snapshot)
        self.assertEqual(self.board.get(0, 0, 0), Cell3D.CHIPPED)
        self.assertEqual(self.board.get(1, 0, 0), Cell3D.SOLID)

    def test_reveal_cell(self):
        # Центр — закрашен, значит «открыть» его нельзя (он и так на месте).
        self.assertFalse(self.board.reveal_cell(1, 1, 1))
        self.assertTrue(self.board.reveal_cell(0, 0, 0))
        self.assertEqual(self.board.get(0, 0, 0), Cell3D.CHIPPED)


class ValidationTests(unittest.TestCase):
    def test_solid_cube_is_not_playable(self):
        puzzle = solid_cube(3)
        self.assertEqual(puzzle.empty_count, 0)
        self.assertTrue(validate_cube(puzzle))

    def test_enclosed_cavity(self):
        # Полая оболочка 4³: середина 2×2×2 недостижима без скола блока фигуры.
        n = 4
        shell = [
            [
                ["0" if (1 <= x <= 2 and 1 <= y <= 2 and 1 <= z <= 2) else "1" for x in range(n)]
                for y in range(n)
            ]
            for z in range(n)
        ]
        puzzle = Puzzle3D(
            id="shell",
            size=n,
            solution=tuple(tuple(tuple(ch == "1" for ch in row) for row in layer) for layer in shell),
        )
        self.assertTrue(has_enclosed_cavities(puzzle))
        self.assertTrue(validate_cube(puzzle))

    def test_center_block_is_fine(self):
        # Один блок в центре — мало, но формально правило плотности ругается.
        issues = validate_cube(puzzle_3())
        self.assertTrue(any("мало" in issue for issue in issues))


if __name__ == "__main__":
    unittest.main()

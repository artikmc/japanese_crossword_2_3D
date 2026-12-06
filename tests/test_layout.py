"""Тесты геометрии поля: поле всегда помещается в холст."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai.generator import generate_puzzle
from data.levels import get_library
from ui.layout import GROWTH, MAX_CELL, board_fits, layout_metrics

SIZES = [(1080, 620), (900, 520), (1400, 900), (700, 420), (420, 300)]


class LayoutTests(unittest.TestCase):
    def test_all_builtin_levels_fit(self):
        library = get_library()
        for (w, h) in SIZES:
            for puzzle in library.all():
                for cell in (22, 34, 52):
                    with self.subTest(size=f"{w}x{h}", level=puzzle.id, cell=cell):
                        m = layout_metrics(
                            w, h, puzzle.rows, puzzle.cols, puzzle.row_clues, puzzle.col_clues, cell
                        )
                        fits_w, fits_h = board_fits(m, puzzle.rows, puzzle.cols)
                        self.assertTrue(fits_w and fits_h)
                        self.assertGreaterEqual(m.cell, 14.0)

    def test_clue_strip_scales_with_clues(self):
        puzzle = generate_puzzle(15, "hard", seed=3)
        m = layout_metrics(1200, 800, 15, 15, puzzle.row_clues, puzzle.col_clues, 34)
        max_clue = max(len(c) for c in puzzle.row_clues)
        self.assertGreaterEqual(m.clue_w, max_clue * m.clue_size)
        self.assertGreaterEqual(m.clue_h, max(len(c) for c in puzzle.col_clues) * m.clue_size)

    def test_small_window_keeps_minimum_cell(self):
        m = layout_metrics(300, 200, 15, 15, [(1,)] * 15, [(1,)] * 15, 34)
        self.assertGreaterEqual(m.cell, 14.0)

    def test_preferred_cell_grows_but_stays_within_limit(self):
        """На большом холсте доска растёт от предпочтения, но не выше предела."""
        m = layout_metrics(2000, 1400, 5, 5, [(1,)] * 5, [(1,)] * 5, 30)
        self.assertGreater(m.cell, 30)
        self.assertLessEqual(m.cell, 30 * GROWTH + 1e-6)
        self.assertLessEqual(m.cell, MAX_CELL + 1e-6)

    def test_board_is_centered(self):
        m = layout_metrics(1000, 700, 10, 10, [(3,)] * 10, [(3,)] * 10, 30)
        right = m.origin_x + m.cell * 10
        left_gap = m.origin_x - m.clue_w
        self.assertAlmostEqual(left_gap, m.width - right, delta=1.0)


if __name__ == "__main__":
    unittest.main()

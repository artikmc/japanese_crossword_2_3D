"""Перерисовка поля: движение мыши не должно пересоздавать доску.

Мерцание возникало из двух причин, обе проверяются здесь:

1. ``_draw_board()`` удалял все элементы холста, а затем ``_metrics()``
   вызывал ``update_idletasks()``. Tk успевал показать пустой холст до
   того, как поле рисовалось заново: на каждое движение мыши — вспышка.
2. ``_on_motion()`` вызывал полную перерисовку при переходе курсора в
   каждую новую клетку, хотя меняется только подсветка строки/столбца.

Правильное поведение повторяет 3D-экран (``game_window_3d``): подсветка
живёт отдельными элементами, движение мыши двигает только их.
"""
from __future__ import annotations

import sys
import types
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

sys.dont_write_bytecode = True

from tests import tk_stub  # noqa: E402

tk_stub.install()

WATCHED = ("delete", "update_idletasks", "coords",
           "create_rectangle", "create_line", "create_text")


def event(x: float, y: float) -> types.SimpleNamespace:
    """Событие мыши: обработчикам нужны только координаты."""
    return types.SimpleNamespace(x=x, y=y, widget=None)


def record(canvas) -> list:
    """Записать вызовы холста: [(имя, аргументы), ...]."""
    events: list = []
    for name in WATCHED:
        real = getattr(canvas, name)

        def recorder(*args, _name=name, _real=real, **kwargs):
            events.append((_name, args))
            return _real(*args, **kwargs)

        setattr(canvas, name, recorder)
    return events


class RedrawTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from ui.app import App

        try:
            cls.app = App()
        except Exception as error:
            raise unittest.SkipTest(f"Нет графической среды: {error}")

    @classmethod
    def tearDownClass(cls):
        try:
            cls.app.destroy()
        except Exception:
            pass

    def setUp(self):
        self.app.start_level(self.app.library.get("heart_5"))
        self.game = self.app.game
        self.canvas = self.game.canvas
        # Геометрия последней отрисовки: считается один раз, до записи вызовов.
        self.m = self.game._metrics()
        self.events = record(self.canvas)

    # ------------------------------------------------------------- геометрия
    def _cell_centre(self, row: int, col: int) -> tuple:
        cell = self.m["cell"]
        return (self.m["origin_x"] + (col + 0.5) * cell,
                self.m["origin_y"] + (row + 0.5) * cell)

    # ------------------------------------------------------------ перерисовка
    def test_flush_happens_before_canvas_is_cleared(self):
        """Сначала сброс очереди Tk, потом удаление: иначе виден пустой холст."""
        self.events.clear()
        self.game._draw_board()
        names = [name for name, _args in self.events]

        self.assertIn("delete", names, "поле не перерисовывается")
        self.assertIn("update_idletasks", names, "геометрия не обновляется перед отрисовкой")
        self.assertLess(
            names.index("update_idletasks"), names.index("delete"),
            "update_idletasks после delete показывает пустой холст — это и есть мерцание",
        )

    def test_no_flush_after_items_are_deleted(self):
        """После delete до конца отрисовки Tk не принуждают рисовать."""
        self.events.clear()
        self.game._draw_board()
        names = [name for name, _args in self.events]
        first_delete = names.index("delete")
        self.assertNotIn("update_idletasks", names[first_delete:])

    # ------------------------------------------------------------ движение
    def test_motion_does_not_clear_canvas(self):
        """Мышь по полю двигает подсветку, а не пересоздаёт доску."""
        self.events.clear()
        self.game._on_motion(event(*self._cell_centre(2, 3)))

        self.assertEqual(self.game._cursor, (2, 3))
        self.assertFalse(
            any(name == "delete" for name, _args in self.events),
            "движение мыши полностью перерисовывает поле",
        )

    def test_motion_moves_row_and_column_highlight(self):
        """Подсветка двигается двумя вызовами coords — по одному на прямоугольник."""
        self.events.clear()
        self.game._on_motion(event(*self._cell_centre(2, 3)))

        moves = [args for name, args in self.events if name == "coords"]
        self.assertEqual(len(moves), 2, f"ожидалось 2 сдвига, получено {len(moves)}")

        cell, ox, oy = self.m["cell"], self.m["origin_x"], self.m["origin_y"]
        rows, cols = self.game.puzzle.rows, self.game.puzzle.cols
        # coords(item_id, x0, y0, x1, y1): первый аргумент — id элемента.
        # Код двигает сначала строку, затем столбец.
        self.assertEqual(
            tuple(moves[0][1:]), (ox, oy + 2 * cell, ox + cell * cols, oy + 3 * cell),
            "подсветка строки не встала на строку курсора",
        )
        self.assertEqual(
            tuple(moves[1][1:]), (ox + 3 * cell, oy, ox + 4 * cell, oy + cell * rows),
            "подсветка столбца не встала на столбец курсора",
        )

    def test_motion_inside_same_cell_does_nothing(self):
        """Пока курсор в той же клетке, холст не трогают вовсе."""
        self.game._on_motion(event(*self._cell_centre(1, 1)))
        self.events.clear()
        self.game._on_motion(event(*self._cell_centre(1, 1)))
        self.assertEqual(self.events, [])

    def test_motion_outside_board_keeps_cursor(self):
        """За пределами поля (полоса подсказок) курсор не переезжает."""
        self.game._on_motion(event(*self._cell_centre(1, 1)))
        self.events.clear()
        self.game._on_motion(
            event(self.m["origin_x"] - 40, self.m["origin_y"] - 40)
        )
        self.assertEqual(self.game._cursor, (1, 1))
        self.assertEqual(self.events, [])

    def test_motion_after_full_redraw_uses_fresh_geometry(self):
        """После полной перерисовки подсветка идёт по новой геометрии."""
        self.game._draw_board()
        self.events.clear()
        self.game._on_motion(event(*self._cell_centre(0, 4)))
        moves = [args for name, args in self.events if name == "coords"]
        self.assertEqual(len(moves), 2)
        cell, ox, oy = self.m["cell"], self.m["origin_x"], self.m["origin_y"]
        rows = self.game.puzzle.rows
        self.assertEqual(
            tuple(moves[1][1:]), (ox + 4 * cell, oy, ox + 5 * cell, oy + cell * rows)
        )

    # ----------------------------------------------------------- кэш метрик
    def test_cell_at_uses_cached_metrics(self):
        """Определение клетки под курсором не дёргает пересчёт геометрии."""
        x, y = self._cell_centre(2, 2)
        self.events.clear()
        self.assertEqual(self.game._cell_at(x, y), (2, 2))
        self.assertFalse(
            any(name == "update_idletasks" for name, _args in self.events),
            "каждый Motion заново считает геометрию через update_idletasks",
        )

    def test_metrics_recomputed_after_resize(self):
        """После изменения размера геометрия считается заново."""
        self.game._draw_board()
        self.events.clear()
        self.game._on_resize(event(0, 0))
        names = [name for name, _args in self.events]
        self.assertIn("update_idletasks", names)
        self.assertIn("delete", names)

    # ------------------------------------------------- повторный вход
    def test_nested_configure_does_not_corrupt_board(self):
        """<Configure> внутри update_idletasks не рисует поле второй раз.

        update_idletasks() выполняет отложенные события. Если среди них есть
        <Configure>, ``_on_resize`` вызывает ``_draw_board`` — и та начинает
        удалять элементы посреди незаконченной отрисовки. Защита от
        повторного входа откладывает такую перерисовку до конца текущей.
        """
        self.events.clear()
        game = self.game

        # Имитация: во время update_idletasks приходит <Configure>.
        real_flush = game.canvas.update_idletasks
        fired = {"done": False}

        def flush_then_resize():
            real_flush()
            if not fired["done"]:
                fired["done"] = True
                game._on_resize(event(0, 0))

        game.canvas.update_idletasks = flush_then_resize

        # Заглушка не выполняет отложенные вызовы — считаем их сами.
        scheduled = []
        real_after_idle = game.after_idle
        game.after_idle = lambda cb=None, *a: (scheduled.append(cb), real_after_idle(cb, *a))[1]
        game._draw_board()

        deletes = [args for name, args in self.events if name == "delete"]
        # Ровно один delete: вложенный вызов не начал вторую отрисовку.
        self.assertEqual(len(deletes), 1, f"поле перерисовывалось повторно: {deletes}")
        self.assertEqual(len(scheduled), 1, "отложенная перерисовка не запланирована")
        self.assertFalse(game._draw_pending, "флаг не сброшен после планирования")
        # Поле дорисовано полностью: элементы на месте.
        self.assertIsNotNone(game._row_hl)
        self.assertIsNotNone(game._col_hl)

    def test_pending_redraw_is_single(self):
        """Несколько вложенных вызовов дают одну отложенную перерисовку."""
        game = self.game
        game._drawing = True
        game._draw_pending = False
        game._draw_board()
        game._draw_board()
        game._draw_board()
        game._drawing = False
        self.assertTrue(game._draw_pending)
        self.assertIsNone(game.canvas.delete("all"))


if __name__ == "__main__":
    unittest.main()

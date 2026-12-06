"""Расчёт геометрии игрового поля — без tkinter.

Вынесено отдельно, чтобы раскладку можно было проверить тестами и
использовать для предпросмотра: ширина полосы подсказок, размер клетки,
левый верхний угол поля.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Sequence, Tuple

CLUE_RATIO = 0.62
MIN_CLUE_SIZE = 13.0
MIN_CELL = 14.0
MAX_CELL = 58.0
GROWTH = 1.25
PADDING = 10.0


@dataclass(frozen=True)
class LayoutMetrics:
    """Размеры и координаты поля внутри холста."""

    width: float
    height: float
    cell: float
    clue_w: float
    clue_h: float
    clue_size: float
    origin_x: float
    origin_y: float

    @property
    def board_w(self) -> float:
        return self.cell * self._cols if hasattr(self, "_cols") else 0.0


def layout_metrics(
    width: float,
    height: float,
    rows: int,
    cols: int,
    row_clues: Sequence[Sequence[int]],
    col_clues: Sequence[Sequence[int]],
    preferred_cell: float,
) -> LayoutMetrics:
    """Посчитать раскладку поля под размеры холста.

    Клетка подсказки уже клетки поля; полоса подсказок занимает столько
    клеток, сколько нужно самой длинной подсказке.
    """
    width = max(200.0, float(width))
    height = max(200.0, float(height))
    rows = max(1, int(rows))
    cols = max(1, int(cols))

    max_clue_cols = max((len(clue) for clue in col_clues), default=1) or 1
    max_clue_rows = max((len(clue) for clue in row_clues), default=1) or 1

    # Полоса подсказок пропорциональна клетке поля, поэтому размер клетки
    # ищется совместно: сперва предел по месту, затем пропорциональная полоса.
    #   width  = cell*cols + max_clue_cols*cell*CLUE_RATIO + 2*PADDING
    # Решаем относительно cell, чтобы поле гарантированно поместилось.
    limit_w = (width - 2 * PADDING) / (cols + max_clue_cols * CLUE_RATIO)
    limit_h = (height - 2 * PADDING) / (rows + max_clue_rows * CLUE_RATIO)
    # Настройка размера клетки — предпочтение; доске разрешено расти, чтобы
    # заполнить окно, но не выше MAX_CELL.
    cell = min(limit_w, limit_h, float(preferred_cell) * GROWTH, MAX_CELL)
    cell = max(MIN_CELL, cell)

    # Полоса подсказок не может быть меньше MIN_CLUE_SIZE на цифру. Если при
    # таком минимуме поле не помещается, уменьшаем клетку поля (но не ниже
    # MIN_CELL) — иначе подписи налезут на доску.
    clue_size = max(MIN_CLUE_SIZE, cell * CLUE_RATIO)
    needed_w = max_clue_cols * clue_size + PADDING
    needed_h = max_clue_rows * clue_size + PADDING
    cell_by_w = (width - 2 * PADDING - needed_w) / cols
    cell_by_h = (height - 2 * PADDING - needed_h) / rows
    cell = max(MIN_CELL, min(cell, cell_by_w, cell_by_h))

    clue_w = max_clue_cols * clue_size + PADDING
    clue_h = max_clue_rows * clue_size + PADDING

    total_w = clue_w + cell * cols
    total_h = clue_h + cell * rows
    origin_x = max(PADDING, (width - total_w) / 2) + clue_w
    origin_y = max(PADDING, (height - total_h) / 2) + clue_h
    return LayoutMetrics(
        width=width,
        height=height,
        cell=cell,
        clue_w=clue_w,
        clue_h=clue_h,
        clue_size=clue_size,
        origin_x=origin_x,
        origin_y=origin_y,
    )


def board_fits(metrics: LayoutMetrics, rows: int, cols: int) -> Tuple[bool, bool]:
    """Помещается ли поле целиком по горизонтали и вертикали."""
    fits_w = metrics.origin_x - metrics.clue_w >= -0.5 and (
        metrics.origin_x + metrics.cell * cols <= metrics.width + 0.5
    )
    fits_h = metrics.origin_y - metrics.clue_h >= -0.5 and (
        metrics.origin_y + metrics.cell * rows <= metrics.height + 0.5
    )
    return fits_w, fits_h

"""Подсказки для трёхмерного кроссворда.

Правила игры: скалывать можно только открытые блоки, поэтому подсказка
обязана предлагать клетку, до которой игрок реально может добраться.
Модуль не зависит от tkinter.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

from core.grid3d import Board3D, Cell3D, Puzzle3D
from core.solver3d import chip_deductions


@dataclass
class Hint3D:
    """Результат подсказки: клетки, линия и текст для интерфейса."""

    kind: str = "logic"
    axis: Optional[str] = None
    i: int = 0
    j: int = 0
    cells: List[Tuple[int, int, int]] = field(default_factory=list)
    clue: Tuple[int, ...] = ()
    message_key: str = "hint3d.none"
    message_params: Dict[str, object] = field(default_factory=dict)

    @property
    def found(self) -> bool:
        return bool(self.cells)


def suggest_hint3d(puzzle: Puzzle3D, board: Board3D) -> Hint3D:
    """Найти линию, где логика даёт доступную для скалывания клетку."""
    deductions = chip_deductions(puzzle, board)
    if not deductions:
        return Hint3D()
    best = deductions[0]
    axis = str(best["axis"])
    i = int(best["i"])  # type: ignore[arg-type]
    j = int(best["j"])  # type: ignore[arg-type]
    cells = list(best["cells"])  # type: ignore[arg-type]
    clue = tuple(best["clue"])  # type: ignore[arg-type]
    clue_text = " ".join(str(value) for value in clue) if clue else "0"
    return Hint3D(
        kind="logic",
        axis=axis,
        i=i,
        j=j,
        cells=cells,
        clue=clue,
        message_key=f"hint3d.{axis}",
        message_params={"clue": clue_text, "count": len(cells)},
    )


def reveal_cell3d(puzzle: Puzzle3D, board: Board3D) -> Tuple[Optional[Tuple[int, int, int]], str]:
    """Открыть одну клетку по решению.

    Сначала берётся логическая подсказка, затем ближайшая к зрителю
    неправильно сколотая клетка, затем открытая пустая. Возвращает
    (клетка, ключ сообщения); клетка None — открывать нечего.
    """
    hint = suggest_hint3d(puzzle, board)
    if hint.found:
        for cell in hint.cells:
            if board.chip(*cell):
                return cell, "hint3d.cell_open"
        # Клетка могла быть уже сколота другой линией — попробовать следующую.
        for cell in hint.cells[1:]:
            if board.chip(*cell):
                return cell, "hint3d.cell_open"

    wrong = board.wrong_chips()
    if wrong:
        # Ближняя к зрителю ошибка: минимальная сумма координат.
        cell = min(wrong, key=lambda item: sum(item))
        board.restore(*cell)
        return cell, "hint3d.cell_restore"

    size = puzzle.size
    for z in range(size):
        for y in range(size):
            for x in range(size):
                if board.get(x, y, z) == Cell3D.SOLID and not puzzle.solution[z][y][x] and board.is_exposed(x, y, z):
                    if board.chip(x, y, z):
                        return (x, y, z), "hint3d.cell_open"
    return None, "hint3d.none"


def reveal_line3d(puzzle: Puzzle3D, board: Board3D) -> List[Tuple[int, int, int]]:
    """Открыть все доступные пустые клетки лучшей линии. Возвращает список."""
    hint = suggest_hint3d(puzzle, board)
    if not hint.found:
        return []
    changed: List[Tuple[int, int, int]] = []
    for cell in hint.cells:
        if board.chip(*cell):
            changed.append(cell)
    return changed


def line_progress3d(puzzle: Puzzle3D, board: Board3D, axis: str, i: int, j: int) -> bool:
    """Собрана ли линия: оставшиеся блоки совпадают с подсказкой."""
    return board.line_done(axis, i, j)


def chips_left(puzzle: Puzzle3D, board: Board3D) -> int:
    """Сколько пустых блоков ещё не сколото (верных)."""
    size = puzzle.size
    left = 0
    for z in range(size):
        for y in range(size):
            for x in range(size):
                if (
                    not puzzle.solution[z][y][x]
                    and board.get(x, y, z) == Cell3D.SOLID
                ):
                    left += 1
    return left

"""Решатель трёхмерного кроссворда.

Логика та же, что в 2D: для каждой линии перебираются все допустимые
расстановки блоков, после чего остаются клетки, одинаковые во всех
вариантах. Проход повторяется по трём осям, пока сетка меняется.
Дополнительно есть перебор с возвратом для проверки единственности
решения маленьких кубов и симуляция игры «только открытые клетки».
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from .grid import Clue
from .grid3d import AXES, Board3D, Cell3D, Puzzle3D, line_cells
from .solver import CAN_EMPTY, CAN_FILL, UNKNOWN, line_mask

Mask3D = List[List[List[int]]]


def _blank_mask(size: int) -> Mask3D:
    return [[[UNKNOWN for _ in range(size)] for _ in range(size)] for _ in range(size)]


def _copy_mask(mask: Mask3D) -> Mask3D:
    return [[[value for value in row] for row in layer] for layer in mask]


def _line_values(mask: Mask3D, axis: str, i: int, j: int, size: int) -> List[int]:
    return [mask[z][y][x] for x, y, z in line_cells(axis, i, j, size)]


def _write_line(mask: Mask3D, axis: str, i: int, j: int, values: Sequence[int]) -> None:
    for (x, y, z), value in zip(line_cells(axis, i, j, len(values)), values):
        mask[z][y][x] = value


def propagate(mask: Mask3D, puzzle: Puzzle3D, limit_passes: int = 100) -> bool:
    """Пронести логические выводы по всем линиям до неподвижной точки.

    Изменяет ``mask`` на месте. Возвращает False при противоречии:
    какая-то линия несовместима с уже известными клетками.
    """
    size = puzzle.size
    for _ in range(limit_passes):
        changed = False
        for axis in AXES:
            for i in range(size):
                for j in range(size):
                    clue = puzzle.line_clue(axis, i, j)
                    known = _line_values(mask, axis, i, j, size)
                    result = line_mask(clue, known)
                    if not any(result):
                        return False
                    for index, value in enumerate(result):
                        if value != known[index] and value in (CAN_FILL, CAN_EMPTY):
                            known[index] = value
                            changed = True
                    _write_line(mask, axis, i, j, known)
        if not changed:
            return True
    return True


def solve_known(puzzle: Puzzle3D) -> Tuple[Mask3D, bool]:
    """Логическое решение куба. Возвращает (маска, признак противоречия)."""
    mask = _blank_mask(puzzle.size)
    ok = propagate(mask, puzzle)
    return mask, not ok


def is_solved_by_logic3d(puzzle: Puzzle3D) -> bool:
    """Решается ли куб чистой логикой, без перебора."""
    mask, failed = solve_known(puzzle)
    if failed:
        return False
    size = puzzle.size
    for z in range(size):
        for y in range(size):
            for x in range(size):
                if mask[z][y][x] == UNKNOWN:
                    return False
    return True


def logic_resolved_ratio(puzzle: Puzzle3D) -> float:
    """Доля клеток, которые выводит чистая логика (0..1)."""
    mask, failed = solve_known(puzzle)
    if failed:
        return 0.0
    size = puzzle.size
    resolved = sum(
        1
        for z in range(size)
        for y in range(size)
        for x in range(size)
        if mask[z][y][x] in (CAN_FILL, CAN_EMPTY)
    )
    return resolved / (size ** 3)


def count_solutions3d(
    puzzle: Puzzle3D,
    limit: int = 2,
    max_nodes: int = 40_000,
) -> int:
    """Число решений, не больше ``limit``.

    Перебор с возвратом: сначала логика, затем ветвление по первой
    неопределённой клетке. Ограничитель узлов защищает от взрыва.
    """
    size = puzzle.size
    solutions = 0
    nodes = 0

    def search(mask: Mask3D) -> None:
        nonlocal solutions, nodes
        if solutions >= limit or nodes >= max_nodes:
            return
        nodes += 1
        if not propagate(mask, puzzle):
            return
        target: Optional[Tuple[int, int, int]] = None
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    if mask[z][y][x] == UNKNOWN:
                        target = (x, y, z)
                        break
                if target:
                    break
            if target:
                break
        if target is None:
            solutions += 1
            return
        x, y, z = target
        for value in (CAN_FILL, CAN_EMPTY):
            if solutions >= limit or nodes >= max_nodes:
                return
            branch = _copy_mask(mask)
            branch[z][y][x] = value
            search(branch)

    search(_blank_mask(size))
    return solutions


def known_from_board(board: Board3D) -> Mask3D:
    """Маска по доске: сколотая клетка точно пуста, остальные неизвестны."""
    size = board.puzzle.size
    mask = _blank_mask(size)
    for z in range(size):
        for y in range(size):
            for x in range(size):
                if board.get(x, y, z) == Cell3D.CHIPPED:
                    mask[z][y][x] = CAN_EMPTY
    return mask


def deduce_mask(puzzle: Puzzle3D, board: Board3D) -> Optional[Mask3D]:
    """Полная логическая маска с учётом уже сколотых клеток.

    None означает противоречие (такое возможно только при ошибке игрока,
    сколовшего лишний блок, — в корректном уровне противоречий нет).
    """
    mask = known_from_board(board)
    if not propagate(mask, puzzle):
        return None
    return mask


def chip_deductions(puzzle: Puzzle3D, board: Board3D) -> List[Dict[str, object]]:
    """Линии, где логика позволяет сколоть хотя бы одну доступную клетку.

    Возвращает список словарей с осью, индексами линии, подсказкой и
    списком клеток, которые точно пусты, ещё не сколоты и открыты.
    Отсортировано по числу доступных клеток.
    """
    size = puzzle.size
    mask = deduce_mask(puzzle, board)
    if mask is None:
        return []
    found: List[Dict[str, object]] = []
    for axis in AXES:
        for i in range(size):
            for j in range(size):
                known = _line_values(mask, axis, i, j, size)
                cells: List[Tuple[int, int, int]] = []
                for index, value in enumerate(known):
                    if value != CAN_EMPTY:
                        continue
                    x, y, z = line_cells(axis, i, j, size)[index]
                    if board.get(x, y, z) != Cell3D.CHIPPED and board.is_exposed(x, y, z):
                        cells.append((x, y, z))
                if cells:
                    found.append(
                        {
                            "axis": axis,
                            "i": i,
                            "j": j,
                            "clue": puzzle.line_clue(axis, i, j),
                            "cells": cells,
                        }
                    )
    found.sort(key=lambda item: (-len(item["cells"]), str(item["axis"])))
    return found


def first_chip_hint(puzzle: Puzzle3D, board: Board3D) -> Optional[Dict[str, object]]:
    """Первая подсказка «здесь точно пусто» или None."""
    found = chip_deductions(puzzle, board)
    return found[0] if found else None


def exposed_logic_solvable(puzzle: Puzzle3D, max_steps: int = 4000) -> bool:
    """Можно ли пройти уровень, скалывая только открытые логические клетки.

    Это правило игры, а не только математика: внутренняя пустая клетка
    бесполезна, если до неё нельзя добраться. Симуляция повторяет ходы
    идеального игрока.
    """
    board = Board3D(puzzle)
    steps = 0
    while not board.is_solved():
        found = chip_deductions(puzzle, board)
        if not found:
            return False
        progress = False
        for hint in found:
            for cell in hint["cells"]:  # type: ignore[index]
                if board.chip(*cell):
                    progress = True
                    steps += 1
                    if steps > max_steps:
                        return False
        if not progress:
            return False
    return True

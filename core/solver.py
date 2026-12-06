"""Алгоритмы проверки и решения японских кроссвордов.

Основа — построчный разбор: для каждой линии перебираются все расстановки
блоков, совместимые с уже известными клетками, после чего определяются
клетки, одинаковые во всех вариантах. Такой проход повторяется, пока сетка
меняется. Этого достаточно для подсказок и для проверки уникальности
сгенерированных уровней; перебор с возвратом применяется как резерв при
подсчёте числа решений.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Sequence, Tuple

from .grid import CellState, Clue, Puzzle, compute_line_clues

# Клетка «может быть закрашена» / «пуста» / «неизвестна» — для побитового разбора.
CAN_FILL = 1
CAN_EMPTY = 2
UNKNOWN = CAN_FILL | CAN_EMPTY


def placements(clue: Clue, length: int) -> List[Tuple[Tuple[int, int], ...]]:
    """Все допустимые расстановки блоков подсказки в линии заданной длины.

    Возвращает список вариантов, каждый — кортеж пар (начало, длина) по блокам.
    """
    if length < 0:
        return []
    if not clue:
        return [tuple()]
    blocks = tuple(clue)
    if sum(blocks) + len(blocks) - 1 > length:
        return []
    results: List[Tuple[Tuple[int, int], ...]] = []

    def walk(index: int, position: int, acc: List[Tuple[int, int]]) -> None:
        if index == len(blocks):
            results.append(tuple(acc))
            return
        block = blocks[index]
        remaining = sum(blocks[index + 1:]) + max(0, len(blocks) - index - 1)
        last_start = length - remaining - block
        for start in range(position, last_start + 1):
            acc.append((start, block))
            walk(index + 1, start + block + 1, acc)
            acc.pop()

    walk(0, 0, [])
    return results


def line_mask(clue: Clue, known: Sequence[int]) -> List[int]:
    """Маска возможного заполнения линии по всем расстановкам.

    known: для каждой клетки UNKNOWN, CAN_FILL или CAN_EMPTY.
    Клетки, где значение 0, несовместимы ни с одной расстановкой.
    """
    length = len(known)
    variants = placements(clue, length)
    if not variants:
        return [0] * length
    mask = [0] * length
    for variant in variants:
        line = [CAN_EMPTY] * length
        for start, size in variant:
            for index in range(start, start + size):
                line[index] = CAN_FILL
        if any(fixed != UNKNOWN and fixed != value for fixed, value in zip(known, line)):
            continue
        for index, value in enumerate(line):
            mask[index] |= value
    return mask


def line_is_valid(clue: Clue, known: Sequence[int]) -> bool:
    """Существует ли хоть одна расстановка, совместимая с известными клетками."""
    return any(line_mask(clue, known))


def deducible_from_mask(mask: Sequence[int]) -> List[Tuple[int, int]]:
    """Клетки, которые точно закрашены (CAN_FILL) или точно пусты (CAN_EMPTY)."""
    result: List[Tuple[int, int]] = []
    for index, value in enumerate(mask):
        if value == CAN_FILL:
            result.append((index, CellState.FILLED))
        elif value == CAN_EMPTY:
            result.append((index, CellState.MARK))
    return result


def _known_from_states(states: Sequence[CellState]) -> List[int]:
    known: List[int] = []
    for state in states:
        if state == CellState.FILLED:
            known.append(CAN_FILL)
        elif state == CellState.MARK:
            known.append(CAN_EMPTY)
        else:
            known.append(UNKNOWN)
    return known


def solve_grid(row_clues: Sequence[Clue], col_clues: Sequence[Clue]) -> List[List[bool]]:
    """Решить кроссворд логикой (построчно).

    Возвращает сетку; клетки, которые логика не определила, остаются False.
    Полноту проверяйте сравнением подсказок с результатом.
    """
    rows, cols = len(row_clues), len(col_clues)
    known = [[UNKNOWN] * cols for _ in range(rows)]
    changed = True
    while changed:
        changed = False
        for r in range(rows):
            mask = line_mask(row_clues[r], known[r])
            for c, value in enumerate(mask):
                if value and value != UNKNOWN and known[r][c] != value:
                    known[r][c] = value
                    changed = True
        for c in range(cols):
            column = [known[r][c] for r in range(rows)]
            mask = line_mask(col_clues[c], column)
            for r, value in enumerate(mask):
                if value and value != UNKNOWN and known[r][c] != value:
                    known[r][c] = value
                    changed = True
    return [[value == CAN_FILL for value in row] for row in known]


def is_solved_by_logic(row_clues: Sequence[Clue], col_clues: Sequence[Clue]) -> bool:
    """Решается ли кроссворд только логикой (без перебора)."""
    grid = solve_grid(row_clues, col_clues)
    return all(compute_line_clues(row) == clue for row, clue in zip(grid, row_clues)) and all(
        compute_line_clues([row[c] for row in grid]) == clue for c, clue in enumerate(col_clues)
    )


def count_solutions(puzzle: Puzzle, limit: int = 2, max_nodes: int = 200_000) -> int:
    """Число решений (не больше limit) перебором с возвратом.

    Используется при генерации уровня и в тестах; ограничитель узлов
    защищает от комбинационного взрыва на больших сетках.
    """
    rows, cols = puzzle.rows, puzzle.cols
    grid = [[False] * cols for _ in range(rows)]
    solutions = 0
    nodes = 0

    def col_possible(col: int, depth: int) -> bool:
        values = [grid[r][col] for r in range(depth)]
        remaining = rows - depth
        known: List[int] = [CAN_FILL if value else CAN_EMPTY for value in values]
        known.extend([UNKNOWN] * remaining)
        return line_is_valid(puzzle.col_clues[col], known)

    def backtrack(row: int, filled: int, needed: int) -> None:
        nonlocal solutions, nodes
        if solutions >= limit or nodes >= max_nodes:
            return
        nodes += 1
        if filled > needed:
            return
        if row == rows:
            if filled == needed and all(
                compute_line_clues([grid[r][c] for r in range(rows)]) == puzzle.col_clues[c]
                for c in range(cols)
            ):
                solutions += 1
            return
        for variant in placements(puzzle.row_clues[row], cols):
            line = [False] * cols
            for start, size in variant:
                for index in range(start, start + size):
                    line[index] = True
            grid[row] = line
            if not all(col_possible(c, row + 1) for c in range(cols)):
                continue
            backtrack(row + 1, filled + sum(line), needed)

    needed = sum(sum(clue) for clue in puzzle.row_clues)
    backtrack(0, 0, needed)
    return solutions


def first_deduction(
    puzzle: Puzzle, states: Sequence[Sequence[CellState]]
) -> Optional[Dict[str, object]]:
    """Найти линию, где можно логически вывести хотя бы одну новую клетку.

    Возвращает словарь с направлением, индексом линии, списком клеток и
    подсказкой — для системы подсказок.
    """
    rows, cols = puzzle.rows, puzzle.cols
    for r in range(rows):
        known = _known_from_states(states[r])
        mask = line_mask(puzzle.row_clues[r], known)
        deductions = [
            (c, state) for c, state in deducible_from_mask(mask) if states[r][c] == CellState.EMPTY
        ]
        if deductions:
            return {
                "orientation": "row",
                "index": r,
                "cells": deductions,
                "clue": puzzle.row_clues[r],
            }
    for c in range(cols):
        column = [states[r][c] for r in range(rows)]
        known = _known_from_states(column)
        mask = line_mask(puzzle.col_clues[c], known)
        deductions = [
            (r, state) for r, state in deducible_from_mask(mask) if states[r][c] == CellState.EMPTY
        ]
        if deductions:
            return {
                "orientation": "col",
                "index": c,
                "cells": deductions,
                "clue": puzzle.col_clues[c],
            }
    return None

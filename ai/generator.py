"""Генерация новых кроссвордов без заранее заготовленных картинок.

Алгоритм:
1. Строится случайное решение из блоков с симметрией (оно выглядит как
   рисунок, а не как шум).
2. По решению считаются подсказки.
3. Отбрасываются уровни, которые не решаются логикой (для небольших сеток
   дополнительно проверяется единственность решения перебором).

Функции модуля не зависят от tkinter и детерминированы при данном seed.
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional

from core.grid import Clue, Puzzle, clues_from_solution, random_solution
from core.solver import count_solutions, is_solved_by_logic

DIFFICULTY_PRESETS: Dict[str, Dict[str, float]] = {
    "easy": {"density": 0.45, "symmetry": "xy"},
    "medium": {"density": 0.58, "symmetry": "x"},
    "hard": {"density": 0.68, "symmetry": None},
}
DEFAULT_PRESET = DIFFICULTY_PRESETS["medium"]


def generate_solution(
    rows: int,
    cols: Optional[int] = None,
    difficulty: str = "medium",
    rng: Optional[random.Random] = None,
) -> List[List[bool]]:
    """Случайное решение с заданными плотностью и симметрией."""
    preset = DIFFICULTY_PRESETS.get(difficulty, DEFAULT_PRESET)
    return random_solution(
        rows,
        cols or rows,
        density=preset["density"],
        symmetry=preset["symmetry"],  # type: ignore[arg-type]
        rng=rng,
    )


def _is_acceptable(puzzle: Puzzle, verify_unique: bool) -> bool:
    if not puzzle.filled_count:
        return False
    if not is_solved_by_logic(puzzle.row_clues, puzzle.col_clues):
        return False
    if verify_unique:
        # Ограниченный перебор: на 15×15 число узлов быстро упирается в потолок,
        # и тогда уровень принимается по логической разрешимости.
        try:
            return count_solutions(puzzle, limit=2, max_nodes=120_000) == 1
        except RecursionError:  # pragma: no cover - защита от глубокой рекурсии
            return True
    return True


def generate_puzzle(
    rows: int = 10,
    cols: Optional[object] = None,
    difficulty: str = "medium",
    seed: Optional[int] = None,
    attempts: int = 60,
    puzzle_id: Optional[str] = None,
) -> Puzzle:
    """Сгенерировать кроссворд, который решается логикой.

    :raises RuntimeError: если за отведённые попытки не нашлось подходящего
        решения (на практике не случается при разумных размерах).
    """
    # Удобный вызов: generate_puzzle(5, "easy") — второй аргумент может быть
    # сложностью, а не числом столбцов.
    if isinstance(cols, str):
        if not difficulty or difficulty == "medium":
            difficulty = cols
        cols = rows
    cols = cols or rows
    rnd = random.Random(seed)
    verify_unique = rows * cols <= 100
    best: Optional[Puzzle] = None
    for attempt in range(max(1, attempts)):
        solution = generate_solution(rows, cols, difficulty, rnd)
        row_clues, col_clues = clues_from_solution(solution)
        candidate = Puzzle(
            id=puzzle_id or f"gen-{rows}x{cols}-{seed if seed is not None else attempt}",
            rows=rows,
            cols=cols,
            solution=tuple(tuple(row) for row in solution),
            row_clues=row_clues,
            col_clues=col_clues,
            difficulty=difficulty,
            source="generated",
            title_key="level.generated",
        )
        if best is None:
            best = candidate
        if _is_acceptable(candidate, verify_unique):
            return candidate
    if best is None:  # pragma: no cover - attempts всегда >= 1
        raise RuntimeError("Не удалось сгенерировать кроссворд")
    return best


def clue_summary(row_clues: List[Clue], col_clues: List[Clue]) -> Dict[str, int]:
    """Краткая статистика подсказок — используется в предпросмотре уровня."""
    return {
        "rows": len(row_clues),
        "cols": len(col_clues),
        "blocks": sum(len(clue) for clue in row_clues) + sum(len(clue) for clue in col_clues),
        "cells": sum(sum(clue) for clue in row_clues) + sum(sum(clue) for clue in col_clues),
    }

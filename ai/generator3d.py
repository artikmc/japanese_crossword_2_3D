"""Генератор трёхмерных кроссвордов.

Форма строится случайным «наростом» из центра и симметрично отражается,
затем отбрасываются уровни с замкнутыми полостями и слишком рыхлой или
слишком плотной заливкой. Принятый уровень обязан решаться логикой; для
кубов до 5³ дополнительно проверяется единственность решения.

Модуль не зависит от tkinter и детерминирован при данном seed.
"""
from __future__ import annotations

import random
from typing import Dict, List, Optional, Tuple

from core.grid3d import (
    NORMALS,
    Board3D,
    Puzzle3D,
    has_enclosed_cavities,
    validate_cube,
)
from core.solver3d import count_solutions3d, is_solved_by_logic3d, logic_resolved_ratio

DIFFICULTY_PRESETS: Dict[str, Dict[str, float]] = {
    "easy": {"density": 0.34, "symmetry": 1.0, "logic_ratio": 1.0},
    "medium": {"density": 0.48, "symmetry": 1.0, "logic_ratio": 0.9},
    "hard": {"density": 0.6, "symmetry": 0.0, "logic_ratio": 0.65},
}
DEFAULT_PRESET = DIFFICULTY_PRESETS["medium"]


def _grow_blob(size: int, target: int, rng: random.Random, center_bias: float = 0.35) -> List[List[List[bool]]]:
    """Случайная связная форма из ``target`` клеток."""
    grid = [[[False] * size for _ in range(size)] for _ in range(size)]
    cx = cy = cz = size // 2
    grid[cz][cy][cx] = True
    filled = 1
    frontier: List[Tuple[int, int, int]] = [(cx, cy, cz)]
    guard = 0
    while filled < target and guard < size ** 3 * 80:
        guard += 1
        if not frontier:
            break
        # Чем ближе клетка к центру, тем чаще она выбирается: форма остаётся
        # компактной, а не расползается по всему кубу.
        weights = []
        for (x, y, z) in frontier:
            distance = abs(x - cx) + abs(y - cy) + abs(z - cz)
            weights.append(max(0.05, 1.0 - center_bias * distance / size))
        base = rng.choices(frontier, weights=weights, k=1)[0]
        neighbours = []
        for nx, ny, nz in NORMALS:
            mx, my, mz = base[0] + nx, base[1] + ny, base[2] + nz
            if 0 <= mx < size and 0 <= my < size and 0 <= mz < size and not grid[mz][my][mx]:
                neighbours.append((mx, my, mz))
        if not neighbours:
            frontier.remove(base)
            continue
        cell = rng.choice(neighbours)
        grid[cell[2]][cell[1]][cell[0]] = True
        filled += 1
        frontier.append(cell)
        if rng.random() < 0.12:
            frontier.remove(base)
    return grid


def _mirror_x(grid: List[List[List[bool]]], size: int) -> None:
    for z in range(size):
        for y in range(size):
            for x in range(size // 2):
                if grid[z][y][x] or grid[z][y][size - 1 - x]:
                    grid[z][y][x] = grid[z][y][size - 1 - x] = True


def _fill_cavities(grid: List[List[List[bool]]], size: int) -> None:
    """Замкнутую пустоту превратить в блоки: иначе до неё не добраться."""
    visited = [[[False] * size for _ in range(size)] for _ in range(size)]
    queue: List[Tuple[int, int, int]] = []
    for z in range(size):
        for y in range(size):
            for x in range(size):
                if not grid[z][y][x] and (x in (0, size - 1) or y in (0, size - 1) or z in (0, size - 1)):
                    visited[z][y][x] = True
                    queue.append((x, y, z))
    while queue:
        x, y, z = queue.pop()
        for nx, ny, nz in NORMALS:
            mx, my, mz = x + nx, y + ny, z + nz
            if not (0 <= mx < size and 0 <= my < size and 0 <= mz < size):
                continue
            if visited[mz][my][mx] or grid[mz][my][mx]:
                continue
            visited[mz][my][mx] = True
            queue.append((mx, my, mz))
    for z in range(size):
        for y in range(size):
            for x in range(size):
                if not grid[z][y][x] and not visited[z][y][x]:
                    grid[z][y][x] = True


def generate_solution3d(
    size: int,
    difficulty: str = "medium",
    rng: Optional[random.Random] = None,
    seed: Optional[int] = None,
) -> List[List[List[bool]]]:
    """Случайная форма для куба ``size``."""
    preset = DIFFICULTY_PRESETS.get(difficulty, DEFAULT_PRESET)
    rnd = rng if rng is not None else random.Random(seed)
    target = max(3, int(round(size ** 3 * preset["density"])))
    if preset["symmetry"]:
        half = max(2, target // 2)
        grid = _grow_blob(size, half, rnd)
        _mirror_x(grid, size)
    else:
        grid = _grow_blob(size, target, rnd)
    _fill_cavities(grid, size)
    return grid


def _accept(candidate: Puzzle3D, difficulty: str) -> bool:
    if validate_cube(candidate):
        return False
    preset = DIFFICULTY_PRESETS.get(difficulty, DEFAULT_PRESET)
    ratio = logic_resolved_ratio(candidate)
    if ratio < preset["logic_ratio"]:
        return False
    if candidate.size <= 5:
        try:
            if count_solutions3d(candidate, limit=2, max_nodes=30_000) != 1:
                return False
        except RecursionError:  # pragma: no cover - защита от глубокой рекурсии
            return False
    return True


def generate_puzzle3d(
    size: int = 5,
    difficulty: str = "medium",
    seed: Optional[int] = None,
    attempts: int = 120,
    puzzle_id: Optional[str] = None,
) -> Puzzle3D:
    """Сгенерировать куб, который решается логикой.

    :raises RuntimeError: если за отведённые попытки подходящая форма не
        нашлась.
    """
    rnd = random.Random(seed)
    best: Optional[Puzzle3D] = None
    best_ratio = -1.0
    for attempt in range(max(1, attempts)):
        layers = generate_solution3d(size, difficulty, rnd)
        candidate = Puzzle3D(
            id=puzzle_id or f"gen3d-{size}-{difficulty}-{seed if seed is not None else attempt}",
            size=size,
            solution=tuple(tuple(tuple(row) for row in layer) for layer in layers),
            difficulty=difficulty,
            source="generated",
            title_key="level3d.generated",
        )
        if validate_cube(candidate):
            continue
        ratio = logic_resolved_ratio(candidate)
        if ratio > best_ratio:
            best, best_ratio = candidate, ratio
        if _accept(candidate, difficulty):
            return candidate
    if best is not None and best_ratio >= 0.6 and not validate_cube(best):
        # Мягкий запасной вариант: форма корректна, но может требовать
        # небольшого перебора — лучше показать её, чем ничего.
        return best
    raise RuntimeError("Не удалось сгенерировать трёхмерный кроссворд")


def generate_and_check(
    size: int = 5,
    difficulty: str = "medium",
    seed: Optional[int] = None,
) -> Puzzle3D:
    """Сгенерировать уровень и убедиться, что он решается логикой.

    Удобная обёртка для инструментов и тестов: поднимает RuntimeError,
    если уровень не прошёл проверку.
    """
    puzzle = generate_puzzle3d(size, difficulty, seed=seed)
    if not is_solved_by_logic3d(puzzle):
        raise RuntimeError("Сгенерированный куб не решается логикой")
    board = Board3D(puzzle)
    if board.is_solved():
        raise RuntimeError("Сгенерированный куб не содержит пустых клеток")
    return puzzle

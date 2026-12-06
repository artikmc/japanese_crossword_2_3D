"""Модель трёхмерного японского кроссворда.

Куб n×n×n, у каждой из 3n² линий своя подсказка. Игрок не закрашивает
клетки, а скалывает пустые блоки: закрашенные блоки — это то, что
осталось. Поэтому состояний у клетки всего два: ``SOLID`` (блок на месте)
и ``CHIPPED`` (блок убран). Скалывать можно только блок, у которого
открыта хотя бы одна грань, — так внутренние клетки становятся доступны
по мере разбора.

Координаты: x — вправо, y — сверху вниз (y=0 — верхняя строка слоя),
z — вглубь (z=0 — передний слой). Решение хранится как ``solution[z][y][x]``.

Модуль не зависит от tkinter и работает в любом окружении.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from .grid import Clue, compute_line_clues

AXES: Tuple[str, str, str] = ("x", "y", "z")
MIN_SIZE = 2
MAX_SIZE = 8

# Шесть направлений в индексах сетки. «Перед» — сторона с меньшим z,
# «верх» — сторона с меньшим y.
NORMALS: Tuple[Tuple[int, int, int], ...] = (
    (1, 0, 0),
    (-1, 0, 0),
    (0, 1, 0),
    (0, -1, 0),
    (0, 0, 1),
    (0, 0, -1),
)


class Cell3D(IntEnum):
    """Состояние клетки куба на поле игрока."""

    SOLID = 0
    CHIPPED = 1


def normalize_layers(
    layers: Iterable[Iterable[Any]],
) -> Tuple[Tuple[Tuple[bool, ...], ...], ...]:
    """Привести слои к кубу ``solution[z][y][x]`` из кортежей bool.

    Слой — последовательность строк вида ``"0110"`` или последовательностей
    значений; все слои, строки и ширина строк должны совпадать.
    """
    result: List[Tuple[Tuple[bool, ...], ...]] = []
    for layer_index, layer in enumerate(layers):
        rows: List[Tuple[bool, ...]] = []
        for row_index, row in enumerate(layer):
            if isinstance(row, str):
                cleaned = row.strip().replace(" ", "")
                if any(ch not in "01.#xX*" for ch in cleaned):
                    raise ValueError(
                        f"Недопустимые символы в слое {layer_index}, строке {row_index}: {row!r}"
                    )
                rows.append(tuple(ch in "1#xX*" for ch in cleaned))
            elif isinstance(row, (list, tuple)):
                rows.append(tuple(bool(value) for value in row))
            else:
                raise ValueError("Строка слоя должна быть строкой или последовательностью")
        result.append(tuple(rows))
    if not result:
        raise ValueError("Решение не может быть пустым")
    size = len(result)
    for layer_index, layer in enumerate(result):
        if len(layer) != size:
            raise ValueError(
                f"Слой {layer_index} содержит {len(layer)} строк, ожидалось {size}"
            )
        for row_index, row in enumerate(layer):
            if len(row) != size:
                raise ValueError(
                    f"Слой {layer_index}, строка {row_index}: длина {len(row)}, ожидалось {size}"
                )
    return tuple(result)


def clues_x(solution: Sequence[Sequence[Sequence[Any]]]) -> List[List[Clue]]:
    """Подсказки вдоль x: ``[z][y]``."""
    size = len(solution)
    return [
        [compute_line_clues([solution[z][y][x] for x in range(size)]) for y in range(size)]
        for z in range(size)
    ]


def clues_y(solution: Sequence[Sequence[Sequence[Any]]]) -> List[List[Clue]]:
    """Подсказки вдоль y: ``[z][x]``."""
    size = len(solution)
    return [
        [compute_line_clues([solution[z][y][x] for y in range(size)]) for x in range(size)]
        for z in range(size)
    ]


def clues_z(solution: Sequence[Sequence[Sequence[Any]]]) -> List[List[Clue]]:
    """Подсказки вдоль z: ``[y][x]``."""
    size = len(solution)
    return [
        [compute_line_clues([solution[z][y][x] for z in range(size)]) for x in range(size)]
        for y in range(size)
    ]


def line_cells(axis: str, i: int, j: int, size: int) -> List[Tuple[int, int, int]]:
    """Клетки линии ``axis`` с фиксированными координатами ``i`` и ``j``.

    Для x: (x, i, j); для y: (i, y, j); для z: (i, j, z).
    """
    if axis == "x":
        return [(x, i, j) for x in range(size)]
    if axis == "y":
        return [(i, y, j) for y in range(size)]
    if axis == "z":
        return [(i, j, z) for z in range(size)]
    raise ValueError(f"Неизвестная ось: {axis!r}")


def lines_through(cell: Tuple[int, int, int]) -> Tuple[Tuple[str, int, int], ...]:
    """Три линии, проходящие через клетку: (ось, i, j)."""
    x, y, z = cell
    return (("x", y, z), ("y", x, z), ("z", x, y))


@dataclass
class Puzzle3D:
    """Трёхмерный кроссворд: решение, подсказки по трём осям, метаданные."""

    id: str
    size: int
    solution: Tuple[Tuple[Tuple[bool, ...], ...], ...]
    x_clues: List[List[Clue]] = field(default_factory=list)
    y_clues: List[List[Clue]] = field(default_factory=list)
    z_clues: List[List[Clue]] = field(default_factory=list)
    title_key: str = "level3d.untitled"
    title: str = ""
    difficulty: str = "easy"
    source: str = "builtin"
    author: str = ""
    palette: str = "sakura"

    def __post_init__(self) -> None:
        self.solution = normalize_layers(self.solution)  # type: ignore[arg-type]
        self.size = len(self.solution)
        if not (MIN_SIZE <= self.size <= MAX_SIZE):
            raise ValueError(
                f"Размер куба должен быть от {MIN_SIZE} до {MAX_SIZE}, получено {self.size}"
            )
        if not (self.x_clues and self.y_clues and self.z_clues):
            self.x_clues = clues_x(self.solution)
            self.y_clues = clues_y(self.solution)
            self.z_clues = clues_z(self.solution)

    # ------------------------------------------------------------- свойства
    @property
    def cell_count(self) -> int:
        return self.size ** 3

    @property
    def filled_count(self) -> int:
        return sum(
            1
            for layer in self.solution
            for row in layer
            for value in row
            if value
        )

    @property
    def empty_count(self) -> int:
        return self.cell_count - self.filled_count

    @property
    def clue_cells(self) -> int:
        """Сумма длин всех подсказок — мера сложности."""
        return sum(
            sum(sum(clue) for clue in family)  # type: ignore[arg-type]
            for family in (self.x_clues, self.y_clues, self.z_clues)
        )

    def get(self, x: int, y: int, z: int) -> bool:
        return bool(self.solution[z][y][x])

    def line_clue(self, axis: str, i: int, j: int) -> Clue:
        """Подсказка линии: i, j — фиксированные координаты (см. line_cells)."""
        if axis == "x":
            return tuple(self.x_clues[j][i])
        if axis == "y":
            return tuple(self.y_clues[j][i])
        if axis == "z":
            return tuple(self.z_clues[j][i])
        raise ValueError(f"Неизвестная ось: {axis!r}")

    # ------------------------------------------------------------ сериализация
    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title_key": self.title_key,
            "title": self.title,
            "difficulty": self.difficulty,
            "source": self.source,
            "author": self.author,
            "palette": self.palette,
            "size": self.size,
            "layers": [
                ["".join("1" if value else "0" for value in row) for row in layer]
                for layer in self.solution
            ],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Puzzle3D":
        """Разобрать уровень из JSON. Слои идут от переднего к заднему."""
        raw_layers = data.get("layers")
        if not isinstance(raw_layers, (list, tuple)) or not raw_layers:
            raise ValueError("В уровне отсутствует поле layers")
        solution = normalize_layers(raw_layers)
        size = len(solution)
        declared = data.get("size")
        if declared is not None:
            try:
                declared_size = int(declared)
            except (TypeError, ValueError):
                raise ValueError("Поле size должно быть числом")
            if declared_size != size:
                raise ValueError(
                    f"Размер в поле size ({declared_size}) не совпадает со слоями ({size})"
                )
        return cls(
            id=str(data.get("id") or "custom3d"),
            size=size,
            solution=solution,
            title_key=str(data.get("title_key") or "level3d.untitled"),
            title=str(data.get("title") or ""),
            difficulty=str(data.get("difficulty") or "easy"),
            source=str(data.get("source") or "builtin"),
            author=str(data.get("author") or ""),
            palette=str(data.get("palette") or "sakura"),
        )


class Board3D:
    """Ход игрока: какие блоки уже сколоты и что из этого следует."""

    def __init__(self, puzzle: Puzzle3D) -> None:
        self.puzzle = puzzle
        size = puzzle.size
        self.grid: List[List[List[Cell3D]]] = [
            [[Cell3D.SOLID for _ in range(size)] for _ in range(size)]
            for _ in range(size)
        ]
        self.chips_total = 0

    # --------------------------------------------------------------- доступ
    def get(self, x: int, y: int, z: int) -> Cell3D:
        return self.grid[z][y][x]

    def in_bounds(self, x: int, y: int, z: int) -> bool:
        size = self.puzzle.size
        return 0 <= x < size and 0 <= y < size and 0 <= z < size

    def is_exposed(self, x: int, y: int, z: int) -> bool:
        """Открыта ли у блока хотя бы одна грань.

        Грань открыта, если соседняя клетка вне куба или уже сколота.
        """
        size = self.puzzle.size
        for nx, ny, nz in NORMALS:
            mx, my, mz = x + nx, y + ny, z + nz
            if not (0 <= mx < size and 0 <= my < size and 0 <= mz < size):
                return True
            if self.grid[mz][my][mx] == Cell3D.CHIPPED:
                return True
        return False

    # ------------------------------------------------------------- изменение
    def chip(self, x: int, y: int, z: int) -> bool:
        """Сколоть блок. Возвращает True, если что-то изменилось."""
        if not self.in_bounds(x, y, z):
            return False
        if self.grid[z][y][x] == Cell3D.CHIPPED:
            return False
        if not self.is_exposed(x, y, z):
            return False
        self.grid[z][y][x] = Cell3D.CHIPPED
        self.chips_total += 1
        return True

    def restore(self, x: int, y: int, z: int) -> bool:
        """Вернуть сколотый блок на место."""
        if not self.in_bounds(x, y, z):
            return False
        if self.grid[z][y][x] == Cell3D.SOLID:
            return False
        self.grid[z][y][x] = Cell3D.SOLID
        self.chips_total = max(0, self.chips_total - 1)
        return True

    def clear(self) -> None:
        size = self.puzzle.size
        self.grid = [
            [[Cell3D.SOLID for _ in range(size)] for _ in range(size)]
            for _ in range(size)
        ]
        self.chips_total = 0

    # --------------------------------------------------------------- линии
    def line_states(self, axis: str, i: int, j: int) -> List[Cell3D]:
        return [self.grid[z][y][x] for x, y, z in line_cells(axis, i, j, self.puzzle.size)]

    def line_done(self, axis: str, i: int, j: int) -> bool:
        """Совпадает ли рисунок оставшихся блоков с подсказкой линии."""
        states = self.line_states(axis, i, j)
        remaining = [state != Cell3D.CHIPPED for state in states]
        return compute_line_clues(remaining) == self.puzzle.line_clue(axis, i, j)

    def done_lines(self) -> int:
        size = self.puzzle.size
        total = 0
        for axis in AXES:
            for i in range(size):
                for j in range(size):
                    if self.line_done(axis, i, j):
                        total += 1
        return total

    def line_needs_work(self, axis: str, i: int, j: int) -> bool:
        """Есть ли в линии что скалывать: хотя бы одна пустая клетка."""
        return any(
            not self.puzzle.solution[z][y][x]
            for x, y, z in line_cells(axis, i, j, self.puzzle.size)
        )

    def work_lines(self) -> Tuple[int, int]:
        """(готово, всего) по линиям, где вообще есть пустые клетки.

        Линии, целиком состоящие из блоков, «готовы» с самого начала —
        считать их прогрессом нельзя.
        """
        size = self.puzzle.size
        done = total = 0
        for axis in AXES:
            for i in range(size):
                for j in range(size):
                    if not self.line_needs_work(axis, i, j):
                        continue
                    total += 1
                    if self.line_done(axis, i, j):
                        done += 1
        return done, total

    # ------------------------------------------------------------- проверка
    def wrong_chips(self) -> List[Tuple[int, int, int]]:
        """Сколотые блоки, которые по решению должны остаться."""
        size = self.puzzle.size
        result: List[Tuple[int, int, int]] = []
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    if (
                        self.grid[z][y][x] == Cell3D.CHIPPED
                        and self.puzzle.solution[z][y][x]
                    ):
                        result.append((x, y, z))
        return result

    def is_solved(self) -> bool:
        size = self.puzzle.size
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    chipped = self.grid[z][y][x] == Cell3D.CHIPPED
                    if chipped == bool(self.puzzle.solution[z][y][x]):
                        return False
        return True

    def correct_chips(self) -> int:
        """Сколько пустых клеток уже сколото правильно."""
        size = self.puzzle.size
        total = 0
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    if (
                        not self.puzzle.solution[z][y][x]
                        and self.grid[z][y][x] == Cell3D.CHIPPED
                    ):
                        total += 1
        return total

    def progress(self) -> float:
        """Доля верно сколотых пустых клеток от всех пустых."""
        total = self.puzzle.empty_count
        if not total:
            return 1.0
        size = self.puzzle.size
        correct = 0
        for z in range(size):
            for y in range(size):
                for x in range(size):
                    if (
                        not self.puzzle.solution[z][y][x]
                        and self.grid[z][y][x] == Cell3D.CHIPPED
                    ):
                        correct += 1
        return correct / total

    # ------------------------------------------------------------- подсказки
    def reveal_cell(self, x: int, y: int, z: int) -> bool:
        """Открыть клетку по решению (сколоть пустую, вернуть лишнюю)."""
        if not self.in_bounds(x, y, z):
            return False
        filled = bool(self.puzzle.solution[z][y][x])
        state = self.grid[z][y][x]
        if filled:
            return self.restore(x, y, z) if state == Cell3D.CHIPPED else False
        if state == Cell3D.CHIPPED:
            return False
        return self.chip(x, y, z)

    # ------------------------------------------------------- снимки для отмены
    def snapshot(self) -> List[List[List[int]]]:
        return [
            [[int(cell) for cell in row] for row in layer]
            for layer in self.grid
        ]

    def restore_snapshot(self, snapshot: Sequence[Sequence[Sequence[int]]]) -> None:
        size = self.puzzle.size
        grid: List[List[List[Cell3D]]] = []
        for z in range(size):
            layer: List[List[Cell3D]] = []
            for y in range(size):
                layer.append([Cell3D(int(snapshot[z][y][x])) for x in range(size)])
            grid.append(layer)
        self.grid = grid
        self.chips_total = sum(
            1 for layer in grid for row in layer for cell in row if cell == Cell3D.CHIPPED
        )


def has_enclosed_cavities(puzzle: Puzzle3D) -> bool:
    """Есть ли пустая клетка, до которой нельзя добраться снаружи.

    Игрок скалывает только открытые блоки, поэтому замкнутая пустота
    внутри фигуры сделала бы уровень нерешаемым.
    """
    size = puzzle.size
    visited = [[[False] * size for _ in range(size)] for _ in range(size)]
    queue: List[Tuple[int, int, int]] = []

    def is_empty(x: int, y: int, z: int) -> bool:
        return not puzzle.solution[z][y][x]

    for z in range(size):
        for y in range(size):
            for x in range(size):
                if not is_empty(x, y, z):
                    continue
                if (
                    x in (0, size - 1)
                    or y in (0, size - 1)
                    or z in (0, size - 1)
                ):
                    visited[z][y][x] = True
                    queue.append((x, y, z))

    while queue:
        x, y, z = queue.pop()
        for nx, ny, nz in NORMALS:
            mx, my, mz = x + nx, y + ny, z + nz
            if not (0 <= mx < size and 0 <= my < size and 0 <= mz < size):
                continue
            if visited[mz][my][mx] or not is_empty(mx, my, mz):
                continue
            visited[mz][my][mx] = True
            queue.append((mx, my, mz))

    for z in range(size):
        for y in range(size):
            for x in range(size):
                if is_empty(x, y, z) and not visited[z][y][x]:
                    return True
    return False


def validate_cube(puzzle: Puzzle3D) -> List[str]:
    """Проверить пригодность уровня для игры. Пустой список — всё хорошо."""
    issues: List[str] = []
    if puzzle.filled_count == 0:
        issues.append("В кубе нет ни одного блока")
    if puzzle.empty_count == 0:
        issues.append("В кубе нет ни одной пустой клетки — скалывать нечего")
    if has_enclosed_cavities(puzzle):
        issues.append("Есть замкнутая пустота: до части клеток нельзя добраться")
    if puzzle.filled_count and puzzle.empty_count:
        ratio = puzzle.filled_count / puzzle.cell_count
        if ratio < 0.15:
            issues.append(f"Слишком мало блоков: {ratio:.0%}")
        if ratio > 0.9:
            issues.append(f"Слишком много блоков: {ratio:.0%}")
    return issues

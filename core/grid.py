"""Модель японского кроссворда: сетка решения, подсказки строк/столбцов,
состояние хода игрока и проверка победы.

Модуль не зависит от tkinter и работает в любом окружении.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import IntEnum
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

Clue = Tuple[int, ...]


class CellState(IntEnum):
    """Состояние клетки на поле игрока."""

    EMPTY = 0
    FILLED = 1
    MARK = 2  # клетка помечена крестиком («здесь пусто»)


def compute_line_clues(line: Sequence[Any]) -> Clue:
    """Подсказка одной линии: длины подряд идущих закрашенных блоков.

    Пустая линия даёт пустой кортеж — в интерфейсе он рисуется как «0».
    """
    clues: List[int] = []
    run = 0
    for value in line:
        if bool(value):
            run += 1
        elif run:
            clues.append(run)
            run = 0
    if run:
        clues.append(run)
    return tuple(clues)


def clues_from_solution(solution: Sequence[Sequence[Any]]) -> Tuple[List[Clue], List[Clue]]:
    """Подсказки по всем строкам и столбцам решения."""
    if not solution:
        return [], []
    cols = len(solution[0])
    row_clues = [compute_line_clues(row) for row in solution]
    col_clues = [compute_line_clues([row[c] for row in solution]) for c in range(cols)]
    return row_clues, col_clues


def normalize_solution(solution: Iterable[Iterable[Any]]) -> Tuple[Tuple[bool, ...], ...]:
    """Привести решение к неизменяемому кортежу кортежей bool, проверив прямоугольность."""
    rows = [tuple(bool(v) for v in row) for row in solution]
    if not rows:
        raise ValueError("Решение не может быть пустым")
    width = len(rows[0])
    if width == 0:
        raise ValueError("Решение не может быть пустым")
    for index, row in enumerate(rows):
        if len(row) != width:
            raise ValueError(f"Строка {index} имеет длину {len(row)}, ожидалось {width}")
    return tuple(rows)


def line_is_solved(clue: Clue, line: Sequence[CellState]) -> bool:
    """Совпадает ли рисунок закрашенных клеток линии с подсказкой."""
    return compute_line_clues([state == CellState.FILLED for state in line]) == clue


def random_solution(
    rows: int,
    cols: int,
    density: float = 0.55,
    symmetry: Optional[str] = "x",
    rng: Optional[random.Random] = None,
) -> List[List[bool]]:
    """Случайное решение с закрашенными блоками.

    Плотность и симметрия дают «картинку», а не шум: клетки заполняются
    блоками шириной 2–4, симметрия отражает рисунок по вертикали/горизонтали
    или относительно центра.
    """
    rnd = rng or random.Random()
    grid = [[False] * cols for _ in range(rows)]
    target = max(1, int(rows * cols * max(0.25, min(0.85, density))))
    filled = 0
    attempts = 0
    while filled < target and attempts < rows * cols * 40:
        attempts += 1
        height = 1 if rnd.random() < 0.35 else rnd.randint(2, min(4, rows))
        width = 1 if rnd.random() < 0.25 else rnd.randint(2, min(4, cols))
        top = rnd.randrange(rows - height + 1)
        left = rnd.randrange(cols - width + 1)
        block = [(r, c) for r in range(top, top + height) for c in range(left, left + width)]
        if any(grid[r][c] for r, c in block):
            continue
        for r, c in block:
            if not grid[r][c]:
                grid[r][c] = True
                filled += 1
    if not any(any(row) for row in grid):
        grid[rows // 2][cols // 2] = True

    if symmetry == "x":
        for r in range(rows):
            for c in range(cols // 2):
                grid[r][cols - 1 - c] = grid[r][c]
    elif symmetry == "y":
        for r in range(rows):
            if rows - 1 - r > r:
                grid[rows - 1 - r] = list(grid[r])
    elif symmetry == "xy":
        for r in range(rows):
            for c in range(cols):
                mirror_r = rows - 1 - r
                mirror_c = cols - 1 - c
                if mirror_r < r or (mirror_r == r and mirror_c < c):
                    grid[mirror_r][mirror_c] = grid[r][c]
        for r in range(rows):
            for c in range(cols // 2):
                if grid[r][c] or grid[r][cols - 1 - c]:
                    grid[r][c] = grid[r][cols - 1 - c] = True
    return grid


@dataclass
class Puzzle:
    """Кроссворд: решение, подсказки, метаданные уровня."""

    id: str
    rows: int
    cols: int
    solution: Tuple[Tuple[bool, ...], ...]
    row_clues: List[Clue] = field(default_factory=list)
    col_clues: List[Clue] = field(default_factory=list)
    title_key: str = "level.untitled"
    title: str = ""
    difficulty: str = "easy"
    source: str = "builtin"
    author: str = ""
    palette: str = "sakura"

    def __post_init__(self) -> None:
        self.solution = normalize_solution(self.solution)
        self.rows = len(self.solution)
        self.cols = len(self.solution[0])
        if not self.row_clues or not self.col_clues:
            self.row_clues, self.col_clues = clues_from_solution(self.solution)
        else:
            self.row_clues = [tuple(c) for c in self.row_clues]
            self.col_clues = [tuple(c) for c in self.col_clues]

    @property
    def size(self) -> int:
        return self.rows

    @property
    def filled_count(self) -> int:
        return sum(1 for row in self.solution for value in row if value)

    @property
    def clue_cells(self) -> int:
        """Сумма длин всех подсказок — мера сложности уровня."""
        return sum(sum(clue) for clue in self.row_clues) + sum(sum(clue) for clue in self.col_clues)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title_key": self.title_key,
            "title": self.title,
            "difficulty": self.difficulty,
            "source": self.source,
            "author": self.author,
            "palette": self.palette,
            "rows": self.rows,
            "cols": self.cols,
            "solution": ["".join("1" if value else "0" for value in row) for row in self.solution],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Puzzle":
        """Разобрать уровень из JSON. Принимает решение строками «1011» или списками."""
        raw_solution = data.get("solution")
        if not isinstance(raw_solution, (list, tuple)) or not raw_solution:
            raise ValueError("В уровне отсутствует поле solution")
        solution: List[Tuple[bool, ...]] = []
        for item in raw_solution:
            if isinstance(item, str):
                cleaned = item.strip().replace(" ", "")
                if any(ch not in "01.#xX*" for ch in cleaned):
                    raise ValueError(f"Недопустимые символы в строке решения: {item!r}")
                solution.append(tuple(ch in "1#xX*" for ch in cleaned))
            elif isinstance(item, (list, tuple)):
                solution.append(tuple(bool(v) for v in item))
            else:
                raise ValueError("Строка решения должна быть строкой или списком")
        puzzle = cls(
            id=str(data.get("id") or "custom"),
            rows=len(solution),
            cols=len(solution[0]),
            solution=tuple(solution),
            title_key=str(data.get("title_key") or "level.untitled"),
            title=str(data.get("title") or ""),
            difficulty=str(data.get("difficulty") or "easy"),
            source=str(data.get("source") or "builtin"),
            author=str(data.get("author") or ""),
            palette=str(data.get("palette") or "sakura"),
        )
        return puzzle


class Board:
    """Ход игрока: состояние клеток, проверки и подсказки для линий."""

    def __init__(self, puzzle: Puzzle) -> None:
        self.puzzle = puzzle
        self.grid: List[List[CellState]] = [
            [CellState.EMPTY for _ in range(puzzle.cols)] for _ in range(puzzle.rows)
        ]
        self.filled_total = 0
        self.marks_total = 0
        self.errors: List[Tuple[int, int]] = []

    # ------------------------------------------------------------- доступ
    def get(self, row: int, col: int) -> CellState:
        return self.grid[row][col]

    def in_bounds(self, row: int, col: int) -> bool:
        return 0 <= row < self.puzzle.rows and 0 <= col < self.puzzle.cols

    def row_states(self, row: int) -> List[CellState]:
        return list(self.grid[row])

    def col_states(self, col: int) -> List[CellState]:
        return [self.grid[r][col] for r in range(self.puzzle.rows)]

    # ----------------------------------------------------------- изменение
    def toggle(self, row: int, col: int) -> CellState:
        """Цикл ЛКМ: пусто → закрашено → крестик → пусто."""
        if not self.in_bounds(row, col):
            raise IndexError((row, col))
        current = self.grid[row][col]
        nxt = {
            CellState.EMPTY: CellState.FILLED,
            CellState.FILLED: CellState.MARK,
            CellState.MARK: CellState.EMPTY,
        }[current]
        self._set(row, col, nxt)
        return nxt

    def paint(self, row: int, col: int, state: CellState) -> None:
        """Установить состояние явно (drag-рисование, авто-крестики)."""
        if self.in_bounds(row, col):
            self._set(row, col, state)

    def _set(self, row: int, col: int, state: CellState) -> None:
        previous = self.grid[row][col]
        if previous == state:
            return
        if previous == CellState.FILLED:
            self.filled_total -= 1
        elif previous == CellState.MARK:
            self.marks_total -= 1
        if state == CellState.FILLED:
            self.filled_total += 1
        elif state == CellState.MARK:
            self.marks_total += 1
        self.grid[row][col] = state

    def clear(self) -> None:
        for r in range(self.puzzle.rows):
            for c in range(self.puzzle.cols):
                self.grid[r][c] = CellState.EMPTY
        self.filled_total = 0
        self.marks_total = 0
        self.errors.clear()

    def auto_cross_line(self, row: int, col: int) -> List[Tuple[int, int]]:
        """Если линия собрана по подсказке, пометить её пустые клетки крестиками."""
        changed: List[Tuple[int, int]] = []
        row_states = self.row_states(row)
        if line_is_solved(self.puzzle.row_clues[row], row_states):
            for c, state in enumerate(row_states):
                if state == CellState.EMPTY:
                    self._set(row, c, CellState.MARK)
                    changed.append((row, c))
        col_states = self.col_states(col)
        if line_is_solved(self.puzzle.col_clues[col], col_states):
            for r, state in enumerate(col_states):
                if state == CellState.EMPTY:
                    self._set(r, col, CellState.MARK)
                    changed.append((r, col))
        return changed

    # ------------------------------------------------------------ проверка
    def wrong_cells(self) -> List[Tuple[int, int]]:
        """Клетки, закрашенные там, где по решению пусто."""
        result: List[Tuple[int, int]] = []
        for r in range(self.puzzle.rows):
            for c in range(self.puzzle.cols):
                if self.grid[r][c] == CellState.FILLED and not self.puzzle.solution[r][c]:
                    result.append((r, c))
        return result

    def is_solved(self) -> bool:
        for r in range(self.puzzle.rows):
            for c in range(self.puzzle.cols):
                should_fill = self.puzzle.solution[r][c]
                if should_fill != (self.grid[r][c] == CellState.FILLED):
                    return False
        return True

    def progress(self) -> float:
        """Доля верно закрашенных клеток от числа закрашенных в решении."""
        total = self.puzzle.filled_count
        if not total:
            return 1.0
        correct = sum(
            1
            for r in range(self.puzzle.rows)
            for c in range(self.puzzle.cols)
            if self.puzzle.solution[r][c] and self.grid[r][c] == CellState.FILLED
        )
        return correct / total

    def line_satisfied(self, row: int, col: int) -> Tuple[bool, bool]:
        """(строка собрана, столбец собран) — для подсветки подсказок."""
        return (
            line_is_solved(self.puzzle.row_clues[row], self.row_states(row)),
            line_is_solved(self.puzzle.col_clues[col], self.col_states(col)),
        )

    # ------------------------------------------------------------ подсказки
    def reveal_cell(self, row: int, col: int) -> bool:
        """Открыть клетку по решению. Возвращает True, если что-то изменилось."""
        if not self.in_bounds(row, col):
            return False
        target = CellState.FILLED if self.puzzle.solution[row][col] else CellState.MARK
        if self.grid[row][col] == target:
            return False
        self._set(row, col, target)
        return True

    def snapshot(self) -> List[List[int]]:
        return [[int(state) for state in row] for row in self.grid]

    def restore(self, snapshot: Sequence[Sequence[int]]) -> None:
        self.grid = [[CellState(int(value)) for value in row] for row in snapshot]
        self.filled_total = sum(
            1 for row in self.grid for value in row if value == CellState.FILLED
        )
        self.marks_total = sum(1 for row in self.grid for value in row if value == CellState.MARK)
        self.errors.clear()

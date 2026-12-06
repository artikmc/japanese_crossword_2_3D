"""Подсказки игроку.

Три уровня помощи:
* ``logic`` — указать линию, в которой есть логический вывод, и подсветить её;
* ``cell`` — открыть одну клетку по решению;
* ``line`` — открыть целую линию.

Все функции принимают модель ``Board`` и не зависят от интерфейса.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional, Tuple

from core.grid import Board, CellState
from core.solver import CAN_EMPTY, CAN_FILL, UNKNOWN, first_deduction, line_mask


@dataclass
class HintResult:
    """Результат подсказки, пригодный для показа в интерфейсе."""

    kind: str
    orientation: Optional[str] = None
    index: Optional[int] = None
    cells: List[Tuple[int, int]] = field(default_factory=list)
    clue: Tuple[int, ...] = ()
    message_key: str = "hint.none"
    message_params: dict = field(default_factory=dict)

    @property
    def found(self) -> bool:
        return bool(self.cells)


def suggest_hint(board: Board) -> HintResult:
    """Найти логическую подсказку: линию и клетки, которые можно вывести."""
    deduction = first_deduction(board.puzzle, board.grid)
    if not deduction:
        return HintResult(kind="logic")
    index = int(deduction["index"])  # type: ignore[arg-type]
    clue = tuple(deduction["clue"])  # type: ignore[arg-type]
    if deduction["orientation"] == "row":
        cells = [(index, int(item[0])) for item in deduction["cells"]]  # type: ignore[index]
        message_key = "hint.row"
    else:
        cells = [(int(item[0]), index) for item in deduction["cells"]]  # type: ignore[index]
        message_key = "hint.col"
    clue_text = " ".join(str(value) for value in clue) if clue else "0"
    return HintResult(
        kind="logic",
        orientation=str(deduction["orientation"]),
        index=index,
        cells=cells,
        clue=clue,
        message_key=message_key,
        message_params={"index": index + 1, "clue": clue_text},
    )


def reveal_best_cell(board: Board) -> HintResult:
    """Открыть одну клетку, которую полезнее всего узнать.

    Приоритет: клетки из логического вывода, затем клетки на пересечении
    самых «нагруженных» линий, затем любая незакрытая по решению.
    """
    deduction = suggest_hint(board)
    for row, col in deduction.cells:
        if board.reveal_cell(row, col):
            return HintResult(
                kind="cell",
                cells=[(row, col)],
                message_key="hint.cell_deduced",
                orientation=deduction.orientation,
                index=deduction.index,
            )

    puzzle = board.puzzle
    candidates: List[Tuple[int, int, int]] = []
    for r in range(puzzle.rows):
        for c in range(puzzle.cols):
            if board.grid[r][c] != CellState.EMPTY:
                continue
            score = len(puzzle.row_clues[r]) + len(puzzle.col_clues[c])
            candidates.append((score, r, c))
    candidates.sort(reverse=True)
    for _score, r, c in candidates:
        if board.reveal_cell(r, c):
            return HintResult(kind="cell", cells=[(r, c)], message_key="hint.cell")
    return HintResult(kind="cell", message_key="hint.none")


def reveal_line(board: Board, orientation: str, index: int) -> HintResult:
    """Открыть всю линию по решению."""
    puzzle = board.puzzle
    if orientation == "row" and 0 <= index < puzzle.rows:
        positions = [(index, c) for c in range(puzzle.cols)]
    elif orientation == "col" and 0 <= index < puzzle.cols:
        positions = [(r, index) for r in range(puzzle.rows)]
    else:
        return HintResult(kind="line", message_key="hint.none")
    cells: List[Tuple[int, int]] = []
    for row, col in positions:
        if board.reveal_cell(row, col):
            cells.append((row, col))
    return HintResult(kind="line", cells=cells, orientation=orientation, index=index, message_key="hint.line")


def line_progress(board: Board, orientation: str, index: int) -> bool:
    """Собрана ли линия по подсказке (для подсветки выполненных подсказок)."""
    puzzle = board.puzzle
    if orientation == "row":
        states = board.row_states(index)
        clue = puzzle.row_clues[index]
    else:
        states = board.col_states(index)
        clue = puzzle.col_clues[index]
    known: List[int] = []
    for state in states:
        if state == CellState.FILLED:
            known.append(CAN_FILL)
        elif state == CellState.MARK:
            known.append(CAN_EMPTY)
        else:
            known.append(UNKNOWN)
    mask = line_mask(clue, known)
    if not mask:
        return False
    resolved = all(value in (CAN_FILL, CAN_EMPTY) for value in mask)
    matches = all(
        (state == CellState.FILLED) == (value == CAN_FILL)
        for state, value in zip(states, mask)
    )
    return bool(resolved and matches)

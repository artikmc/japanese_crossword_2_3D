"""Предпросмотр: мини-поле кроссворда и карточка темы."""

from __future__ import annotations

import tkinter as tk
from typing import Any, Dict, Optional

from core.grid import Puzzle
from ui import font


class BoardPreview(tk.Canvas):
    """Маленький неактивный предпросмотр кроссворда (для списка уровней)."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        puzzle: Optional[Puzzle] = None,
        size: int = 120,
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, width=size, height=size, bg=theme["surface"], **kwargs)
        self.theme = theme
        self.puzzle = puzzle
        self.size = size
        self.bind("<Configure>", lambda _event: self.redraw())
        self.redraw()

    def set_puzzle(self, puzzle: Optional[Puzzle]) -> None:
        self.puzzle = puzzle
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        if self.puzzle is None:
            return
        width = max(self.winfo_width(), self.size)
        height = max(self.winfo_height(), self.size)
        cell = max(2.0, min(width / self.puzzle.cols, height / self.puzzle.rows))
        offset_x = (width - cell * self.puzzle.cols) / 2
        offset_y = (height - cell * self.puzzle.rows) / 2
        for r, row in enumerate(self.puzzle.solution):
            for c, filled in enumerate(row):
                x0 = offset_x + c * cell
                y0 = offset_y + r * cell
                self.create_rectangle(
                    x0, y0, x0 + cell, y0 + cell,
                    fill=self.theme["cell_filled"] if filled else self.theme["cell_bg"],
                    outline=self.theme["grid_line"],
                    width=1 if cell > 5 else 0,
                )

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.redraw()


class ThemePreview(tk.Canvas):
    """Миниатюра темы: фон, панель, акцентная кнопка и клетки поля."""

    def __init__(
        self,
        master: tk.Misc,
        theme: Dict[str, str],
        size: tuple = (150, 96),
        **kwargs: Any,
    ) -> None:
        kwargs.setdefault("bd", 0)
        kwargs.setdefault("highlightthickness", 0)
        super().__init__(master, width=size[0], height=size[1], bg=theme["surface"], **kwargs)
        self.theme = theme
        self._size = size
        self.bind("<Configure>", lambda _event: self.redraw())
        self.redraw()

    def redraw(self) -> None:
        self.delete("all")
        width = self.winfo_width() if self.winfo_width() > 1 else self._size[0]
        height = self.winfo_height() if self.winfo_height() > 1 else self._size[1]
        self.create_rectangle(0, 0, width, height, fill=self.theme["bg"], outline="")
        self.create_rectangle(
            width * 0.08, height * 0.14, width * 0.92, height * 0.86,
            fill=self.theme["surface"], outline=self.theme["grid_line"],
        )
        self.create_rectangle(
            width * 0.15, height * 0.26, width * 0.55, height * 0.36,
            fill=self.theme["accent"], outline="",
        )
        cell = min(width * 0.09, height * 0.12)
        start_x = width * 0.15
        start_y = height * 0.46
        for r in range(3):
            for c in range(4):
                filled = (r + c) % 3 == 0
                self.create_rectangle(
                    start_x + c * cell, start_y + r * cell,
                    start_x + (c + 1) * cell, start_y + (r + 1) * cell,
                    fill=self.theme["cell_filled"] if filled else self.theme["cell_bg"],
                    outline=self.theme["grid_line"],
                )

    def set_theme(self, theme: Dict[str, str]) -> None:
        self.theme = theme
        self.configure(bg=theme["surface"])
        self.redraw()
